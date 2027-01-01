mod pi;
mod tasks;

use anyhow::{Context, Result};
use chrono::Local;
use clap::{Parser, ValueEnum};
use pi::{PiStats, ToolTraceEvent, TraceTurn, round1, round2, run_pi_json, systemd_scope_available};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::collections::{HashMap, HashSet};
use std::fs::{self, OpenOptions};
use std::io::Write;
use std::path::{Path, PathBuf};
use std::sync::Arc;
use std::time::Instant;
use tasks::{
    DEFAULT_BASE_URL, compute_rlvr_reward, grade_task, lookup_model, prepare_tasks, suite_filter,
    warm_swap,
};
use tokio::sync::{Mutex, Semaphore};

const DEFAULT_ROOT: &str = ".";

#[derive(Debug, Clone, Copy, ValueEnum)]
enum SuiteArg {
    Canary,
    Canary3,
    Full,
    HarderV2,
    Brutal,
}

impl SuiteArg {
    fn as_str(self) -> &'static str {
        match self {
            SuiteArg::Canary => "canary",
            SuiteArg::Canary3 => "canary3",
            SuiteArg::Full => "full",
            SuiteArg::HarderV2 => "harder_v2",
            SuiteArg::Brutal => "brutal",
        }
    }
}

#[derive(Debug, Parser)]
#[command(name = "basalt-eval", about = "Shift-left parallel LPT coding benchmark runner in Rust")]
struct Cli {
    /// Suite preset: canary (2 tasks, ~2m), canary3 (3 tasks), full (12 tasks / 128 tests), brutal (6 tasks / 72 tests), harder-v2
    #[arg(long, value_enum, default_value_t = SuiteArg::Canary)]
    suite: SuiteArg,

    /// Explicit comma-separated task names (overrides --suite)
    #[arg(long, default_value = "")]
    tasks: String,

    /// Comma-separated presets (nemo, w2e, nemo_full, muse_nvfp4, muse_stq) or '<provider>/<model_id>' pairs
    #[arg(long, default_value = "muse_nvfp4")]
    models: String,

    /// Thinking level passed to pi (--thinking)
    #[arg(long, default_value = "high")]
    thinking: String,

    /// Per-worker cgroup v2 MemoryMax via systemd-run --user --scope on Linux (set "none" to disable)
    #[arg(long, default_value = "3G")]
    worker_memory_max: String,

    /// Concurrent pi workers per model (1..4)
    #[arg(long, default_value_t = 4)]
    jobs: usize,

    /// Unique run ID so stale checkpoints never silently skip a changed build
    #[arg(long)]
    run_id: Option<String>,

    /// Stack label recorded in the JSON receipt
    #[arg(long, default_value = "custom")]
    stack: String,

    /// Basalt server base URL (only used for warm-swapping 'basalt' provider models)
    #[arg(long, default_value = DEFAULT_BASE_URL)]
    base_url: String,

    /// Benchmark workspace root (defaults to current directory)
    #[arg(long, default_value = DEFAULT_ROOT)]
    root: PathBuf,

    /// Output directory for JSON receipts
    #[arg(long)]
    out_dir: Option<PathBuf>,

    /// Skip Basalt HTTP warm-swap requests before each model arm
    #[arg(long)]
    skip_warm_swap: bool,

    /// Skip restoring nemochonk-nano-95b on Basalt at the end
    #[arg(long)]
    no_restore: bool,

    /// Enable RLVR rollout harvesting (writes full multi-turn JSONL traces + verifiable rewards; blocked on held-out eval suites unless --allow-eval-harvest is explicitly passed for smoke tests)
    #[arg(long)]
    collect_rlvr: bool,

    /// Explicit override only for collector smoke tests (never use for real training!)
    #[arg(long)]
    allow_eval_harvest: bool,

    /// Number of independent rollouts per task when --collect-rlvr is set (e.g. G=4)
    #[arg(long, default_value_t = 1)]
    group_size: usize,

    /// Directory for RLVR JSONL trace output (defaults to <root>/rlvr_traces)
    #[arg(long)]
    trace_dir: Option<PathBuf>,
}

#[derive(Debug, Clone, Serialize)]
struct RlvrEpisode {
    group_id: String,
    sample_id: usize,
    run_id: String,
    model: String,
    stack: String,
    suite: String,
    task: String,
    prompt: String,
    returncode: i32,
    elapsed_s: f64,
    passed: u32,
    expected: u32,
    errors: u32,
    test_pass_rate: f64,
    output_tokens: u64,
    tool_rounds: u32,
    reward: f64,
    turns: Vec<TraceTurn>,
    tool_events: Vec<ToolTraceEvent>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
struct TaskRecord {
    suite: String,
    task: String,
    returncode: i32,
    elapsed_s: f64,
    grade_s: f64,
    hidden_passed: u32,
    hidden_failed: u32,
    hidden_errors: u32,
    hidden_total: u32,
    #[serde(flatten)]
    stats: PiStats,
    stderr_tail: String,
    grade_tail: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
struct RunSummary {
    hidden_passed: u32,
    hidden_total: u32,
    pass_rate_pct: f64,
    makespan_s: f64,
    setup_s: f64,
    swap_s: f64,
    sum_task_elapsed_s: f64,
    sum_llm_active_s: f64,
    sum_tool_s: f64,
    sum_grade_s: f64,
    parallel_efficiency_x: f64,
    total_output_tokens: u64,
    effective_makespan_tok_s: f64,
    aggregate_llm_tok_s: f64,
    total_turns: u32,
    total_tool_calls: u32,
    prefix_cache_hit_pct: f64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
struct RunReceipt {
    run_id: String,
    suite: String,
    jobs: usize,
    stack: String,
    model: String,
    updated_at: String,
    completed_tasks: usize,
    total_tasks: usize,
    summary: RunSummary,
    tasks: Vec<TaskRecord>,
}

fn load_baseline_elapsed(path: &Path) -> HashMap<String, f64> {
    let mut map = HashMap::new();
    let Ok(text) = fs::read_to_string(path) else {
        return map;
    };
    let Ok(val) = serde_json::from_str::<Value>(&text) else {
        return map;
    };
    if let Some(arr) = val.get("tasks").and_then(Value::as_array) {
        for item in arr {
            if let (Some(name), Some(el)) = (
                item.get("task").and_then(Value::as_str),
                item.get("elapsed_s").and_then(Value::as_f64),
            ) {
                map.insert(name.to_string(), el);
            }
        }
    }
    map
}

fn atomic_write_json<T: Serialize>(path: &Path, val: &T) -> Result<()> {
    let tmp = path.with_extension("json.tmp");
    let body = serde_json::to_string_pretty(val)?;
    fs::write(&tmp, body).with_context(|| format!("failed to write {}", tmp.display()))?;
    fs::rename(&tmp, path).with_context(|| format!("failed to rename to {}", path.display()))?;
    Ok(())
}

fn summarize(results: &[TaskRecord], makespan_s: f64, setup_s: f64, swap_s: f64) -> RunSummary {
    let hidden_passed: u32 = results.iter().map(|r| r.hidden_passed).sum();
    let hidden_total: u32 = results.iter().map(|r| r.hidden_total).sum();
    let sum_task_elapsed_s = round2(results.iter().map(|r| r.elapsed_s).sum());
    let sum_llm_active_s = round2(results.iter().map(|r| r.stats.llm_active_s).sum());
    let sum_tool_s = round2(results.iter().map(|r| r.stats.tool_total_s).sum());
    let sum_grade_s = round2(results.iter().map(|r| r.grade_s).sum());
    let total_output_tokens: u64 = results.iter().map(|r| r.stats.output_tokens).sum();
    let total_in: u64 = results.iter().map(|r| r.stats.input_tokens).sum();
    let total_cr: u64 = results.iter().map(|r| r.stats.cache_read_tokens).sum();

    RunSummary {
        hidden_passed,
        hidden_total,
        pass_rate_pct: if hidden_total > 0 {
            round2(100.0 * hidden_passed as f64 / hidden_total as f64)
        } else {
            0.0
        },
        makespan_s,
        setup_s,
        swap_s,
        sum_task_elapsed_s,
        sum_llm_active_s,
        sum_tool_s,
        sum_grade_s,
        parallel_efficiency_x: if makespan_s > 0.05 {
            round2(sum_task_elapsed_s / makespan_s)
        } else {
            1.0
        },
        total_output_tokens,
        effective_makespan_tok_s: if makespan_s > 0.05 {
            round1(total_output_tokens as f64 / makespan_s)
        } else {
            0.0
        },
        aggregate_llm_tok_s: if sum_llm_active_s > 0.05 {
            round1(total_output_tokens as f64 / sum_llm_active_s)
        } else {
            0.0
        },
        total_turns: results.iter().map(|r| r.stats.turns).sum(),
        total_tool_calls: results.iter().map(|r| r.stats.tool_calls).sum(),
        prefix_cache_hit_pct: if total_in + total_cr > 0 {
            round2(100.0 * total_cr as f64 / (total_in + total_cr) as f64)
        } else {
            0.0
        },
    }
}

#[tokio::main]
async fn main() -> Result<()> {
    let cli = Cli::parse();
    let run_id = cli
        .run_id
        .unwrap_or_else(|| Local::now().format("rs_%Y%m%d_%H%M%S").to_string());
    let out_dir = cli.out_dir.unwrap_or_else(|| cli.root.join("bench_runs"));
    fs::create_dir_all(&out_dir)?;

    let (suite_name, selected): (String, Option<Vec<String>>) = if !cli.tasks.trim().is_empty() {
        let list = cli
            .tasks
            .split(',')
            .map(|s| s.trim().to_string())
            .filter(|s| !s.is_empty())
            .collect();
        ("custom".to_string(), Some(list))
    } else {
        let name = cli.suite.as_str().to_string();
        let list = suite_filter(&name).map(|v| v.into_iter().map(str::to_string).collect());
        (name, list)
    };

    let wanted_models: Vec<String> = cli
        .models
        .split(',')
        .map(|s| s.trim().to_string())
        .filter(|s| !s.is_empty())
        .collect();

    let client = reqwest::Client::new();
    let t_total = Instant::now();

    let trace_dir = cli.trace_dir.unwrap_or_else(|| cli.root.join("rlvr_traces"));
    if cli.collect_rlvr {
        if !cli.allow_eval_harvest {
            anyhow::bail!(
                "Refusing to run --collect-rlvr on held-out eval suite '{suite_name}' (train/eval contamination firewall). Use a disjoint training manifest from AOOSTAR, or pass --allow-eval-harvest ONLY for collector smoke tests."
            );
        }
        fs::create_dir_all(&trace_dir)?;
    }
    let group_size = if cli.collect_rlvr { cli.group_size.max(1) } else { 1 };
    let capture_trace = cli.collect_rlvr;
    let want_mem_cap = !cli.worker_memory_max.eq_ignore_ascii_case("none")
        && !cli.worker_memory_max.trim().is_empty();
    if want_mem_cap && !systemd_scope_available() {
        eprintln!(
            "[note] systemd-run --user --scope is unavailable on this host; running workers without cgroup MemoryMax={}",
            cli.worker_memory_max
        );
    }

    let mut used_basalt_swap = false;
    for mkey in &wanted_models {
        let mcfg = lookup_model(mkey)?;
        let baseline_map = if mcfg.baseline_json.is_empty() {
            HashMap::new()
        } else {
            load_baseline_elapsed(&cli.root.join(&mcfg.baseline_json))
        };
        let out_json = out_dir.join(format!("bench_{run_id}_{}.json", mcfg.key));
        let trace_jsonl = trace_dir.join(format!("rlvr_{run_id}_{}.jsonl", mcfg.key));

        let mut prev_results: Vec<TaskRecord> = Vec::new();
        let mut done_names: HashSet<String> = HashSet::new();
        let mut prev_makespan_s = 0.0_f64;
        if !cli.collect_rlvr
            && out_json.exists()
            && let Ok(text) = fs::read_to_string(&out_json)
            && let Ok(rec) = serde_json::from_str::<RunReceipt>(&text)
        {
            prev_makespan_s = rec.summary.makespan_s.max(0.0);
            for r in rec.tasks {
                done_names.insert(r.task.clone());
                prev_results.push(r);
            }
        }

        let t_setup = Instant::now();
        let mut expanded_tasks: Vec<(usize, tasks::TaskSpec)> = Vec::new();
        for g in 0..group_size {
            let ws_tag = if group_size > 1 {
                format!("{}_{}_g{}", mcfg.key, run_id, g)
            } else {
                format!("{}_{}", mcfg.key, run_id)
            };
            let empty_done = HashSet::new();
            let batch = prepare_tasks(
                &cli.root,
                &ws_tag,
                &suite_name,
                selected.as_deref(),
                &baseline_map,
                if cli.collect_rlvr { &empty_done } else { &done_names },
            )
            .await?;
            for t in batch {
                if cli.collect_rlvr || !done_names.contains(&t.name) {
                    expanded_tasks.push((g, t));
                }
            }
        }
        // Keep LPT ordering across all group rollouts
        expanded_tasks.sort_by(|a, b| b.1.est_s.total_cmp(&a.1.est_s));
        let setup_s = round2(t_setup.elapsed().as_secs_f64());

        if expanded_tasks.is_empty() {
            println!("[resume] {}: all tasks already complete", mcfg.key);
            continue;
        }

        let t_swap = Instant::now();
        if !mcfg.skip_warm_swap && !cli.skip_warm_swap {
            warm_swap(&client, &cli.base_url, &mcfg.model_id).await?;
            used_basalt_swap = true;
        }
        let swap_s = round2(t_swap.elapsed().as_secs_f64());

        let total_tasks = expanded_tasks.len() + prev_results.len();
        println!(
            "\n=== START [{}] model={} suite={} jobs={} G={} tasks={}/{} setup={}s swap={}s ===",
            mcfg.key,
            mcfg.model_id,
            suite_name,
            cli.jobs,
            group_size,
            expanded_tasks.len(),
            total_tasks,
            setup_s,
            swap_s
        );

        let t_arm = Instant::now();
        let sem = Arc::new(Semaphore::new(cli.jobs.max(1)));
        let shared = Arc::new(Mutex::new(prev_results));

        let mut handles = Vec::new();
        for (sample_id, task) in expanded_tasks {
            let sem = Arc::clone(&sem);
            let shared = Arc::clone(&shared);
            let root = cli.root.clone();
            let out_json = out_json.clone();
            let trace_jsonl = trace_jsonl.clone();
            let run_id = run_id.clone();
            let suite_name = suite_name.clone();
            let stack = cli.stack.clone();
            let provider = mcfg.provider.clone();
            let model_id = mcfg.model_id.clone();
            let thinking = cli.thinking.clone();
            let worker_memory_max = if cli.worker_memory_max.eq_ignore_ascii_case("none")
                || cli.worker_memory_max.trim().is_empty()
            {
                None
            } else {
                Some(cli.worker_memory_max.clone())
            };
            let jobs = cli.jobs;

            handles.push(tokio::spawn(async move {
                let _permit = sem.acquire_owned().await?;
                let outcome = run_pi_json(
                    &provider,
                    &model_id,
                    &thinking,
                    &task.prompt,
                    &task.cwd,
                    task.timeout_s,
                    capture_trace,
                    worker_memory_max.as_deref(),
                )
                .await?;
                let t_g = Instant::now();
                let grade = grade_task(&root, &task.suite, &task.name, &task.cwd).await?;
                let grade_s = round2(t_g.elapsed().as_secs_f64());

                let task_label = if group_size > 1 {
                    format!("{}#g{}", task.name, sample_id)
                } else {
                    task.name.clone()
                };
                let rec = TaskRecord {
                    suite: task.suite.clone(),
                    task: task_label.clone(),
                    returncode: outcome.returncode,
                    elapsed_s: outcome.elapsed_s,
                    grade_s,
                    hidden_passed: grade.passed,
                    hidden_failed: grade.failed,
                    hidden_errors: grade.errors,
                    hidden_total: grade.total,
                    stats: outcome.stats.clone(),
                    stderr_tail: outcome.stderr_tail,
                    grade_tail: grade.output_tail,
                };

                let mut guard = shared.lock().await;
                guard.push(rec);
                let makespan_s = round2(prev_makespan_s + t_arm.elapsed().as_secs_f64());
                let summary = summarize(&guard, makespan_s, setup_s, swap_s);
                let receipt = RunReceipt {
                    run_id: run_id.clone(),
                    suite: suite_name.clone(),
                    jobs,
                    stack: stack.clone(),
                    model: format!("{provider}/{model_id}:{thinking}"),
                    updated_at: Local::now().to_rfc3339(),
                    completed_tasks: guard.len(),
                    total_tasks,
                    summary,
                    tasks: guard.clone(),
                };
                atomic_write_json(&out_json, &receipt)?;

                if capture_trace {
                    let reward = compute_rlvr_reward(
                        grade.passed,
                        grade.total,
                        outcome.stats.output_tokens,
                        outcome.stats.turns,
                        15_000.0,
                        12.0,
                    );
                    let ep = RlvrEpisode {
                        group_id: format!("{run_id}/{}", task.name),
                        sample_id,
                        run_id,
                        model: model_id,
                        stack,
                        suite: task.suite,
                        task: task.name,
                        prompt: task.prompt,
                        returncode: outcome.returncode,
                        elapsed_s: outcome.elapsed_s,
                        passed: grade.passed,
                        expected: grade.total,
                        errors: grade.errors,
                        test_pass_rate: if grade.total > 0 {
                            round2(grade.passed as f64 / grade.total as f64)
                        } else {
                            0.0
                        },
                        output_tokens: outcome.stats.output_tokens,
                        tool_rounds: outcome.stats.turns,
                        reward,
                        turns: outcome.trace_turns,
                        tool_events: outcome.tool_events,
                    };
                    let mut f = OpenOptions::new().create(true).append(true).open(&trace_jsonl)?;
                    writeln!(f, "{}", serde_json::to_string(&ep)?)?;
                }

                let mut tools_sorted: Vec<_> = outcome.stats.tool_breakdown.iter().collect();
                tools_sorted.sort_by(|a, b| b.1.total_s.total_cmp(&a.1.total_s));
                let top_tools: Vec<String> = tools_sorted
                    .into_iter()
                    .take(3)
                    .map(|(k, v)| format!("{k}={:.1}s({})", v.total_s, v.count))
                    .collect();

                println!(
                    "  [{}/{}] {}: {}/{} | wall={}s (llm={}s, tools={}s [{}], grade={}s) | out={} tok @ {} t/s | makespan={}s",
                    guard.len(),
                    total_tasks,
                    task_label,
                    grade.passed,
                    grade.total,
                    outcome.elapsed_s,
                    outcome.stats.llm_active_s,
                    outcome.stats.tool_total_s,
                    top_tools.join(", "),
                    grade_s,
                    outcome.stats.output_tokens,
                    outcome.stats.llm_tok_s,
                    makespan_s
                );
                Ok::<(), anyhow::Error>(())
            }));
        }

        for h in handles {
            h.await??;
        }

        let final_json = fs::read_to_string(&out_json)?;
        let final_rec: RunReceipt = serde_json::from_str(&final_json)?;
        println!("\n=== DONE [{}] -> {} ===", mcfg.key, out_json.display());
        println!("{}", serde_json::to_string_pretty(&final_rec.summary)?);
    }

    if used_basalt_swap && !cli.no_restore && !cli.skip_warm_swap {
        warm_swap(&client, &cli.base_url, "nemochonk-nano-95b").await?;
    }

    println!("\n=== ALL ARMS COMPLETE in {:.1}s ===", t_total.elapsed().as_secs_f64());
    Ok(())
}
