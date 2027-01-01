//! Task catalog, LPT ordering, Basalt HTTP warm-swap, and workspace setup/grading bridge.

use crate::pi::systemd_scope_available;
use anyhow::{Context, Result, bail};
use serde::{Deserialize, Serialize};
use serde_json::json;
use std::collections::HashMap;
use std::path::{Path, PathBuf};
use std::time::Duration;
use tokio::process::Command;

pub const DEFAULT_BASE_URL: &str = "http://127.0.0.1:8080";

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct TaskSpec {
    pub suite: String,
    pub name: String,
    pub prompt: String,
    pub cwd: PathBuf,
    pub timeout_s: u64,
    pub est_s: f64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct GradeResult {
    pub passed: u32,
    pub failed: u32,
    pub errors: u32,
    pub total: u32,
    pub output_tail: String,
}

#[derive(Debug, Clone, Copy)]
pub struct ModelConfig {
    pub key: &'static str,
    pub provider: &'static str,
    pub model_id: &'static str,
    pub baseline_json: &'static str,
    pub skip_warm_swap: bool,
}

pub const MODELS: &[ModelConfig] = &[
    ModelConfig {
        key: "nemo",
        provider: "basalt",
        model_id: "nemochonk-concise",
        baseline_json: "bench_128_dec27_nemo.json",
        skip_warm_swap: false,
    },
    ModelConfig {
        key: "w2e",
        provider: "basalt",
        model_id: "nemochonk-w2e",
        baseline_json: "bench_128_dec27_nemo.json",
        skip_warm_swap: false,
    },
    ModelConfig {
        key: "nemo_full",
        provider: "basalt",
        model_id: "nemochonk-nano-95b",
        baseline_json: "bench_128_dec27_nemo.json",
        skip_warm_swap: false,
    },
    ModelConfig {
        key: "muse_nvfp4",
        provider: "basalt",
        model_id: "muse-glimmer-1.5-30b",
        baseline_json: "bench_128_dec27_muse_nvfp4.json",
        skip_warm_swap: false,
    },
    ModelConfig {
        key: "muse_stq",
        provider: "basalt",
        model_id: "muse-glimmer-1.5-30b-stq",
        baseline_json: "bench_128_dec27_muse_stq.json",
        skip_warm_swap: false,
    },
    ModelConfig {
        key: "kimi_k32_flash",
        provider: "verda",
        model_id: "kimi-k3-2-flash",
        baseline_json: "bench_128_dec27_muse_nvfp4.json",
        skip_warm_swap: true,
    },
    ModelConfig {
        key: "kimi_k31_pro",
        provider: "verda",
        model_id: "kimi-k3-1-pro",
        baseline_json: "bench_128_dec27_nemo.json",
        skip_warm_swap: true,
    },
    ModelConfig {
        key: "deepseek_41_flash",
        provider: "verda",
        model_id: "deepseek-4-1-flash-1214",
        baseline_json: "bench_128_dec27_muse_nvfp4.json",
        skip_warm_swap: true,
    },
    ModelConfig {
        key: "qwen4_max",
        provider: "verda",
        model_id: "qwen4-max",
        baseline_json: "bench_128_dec27_muse_nvfp4.json",
        skip_warm_swap: true,
    },
];

#[derive(Debug, Clone)]
pub struct ResolvedModel {
    pub key: String,
    pub provider: String,
    pub model_id: String,
    pub baseline_json: String,
    pub skip_warm_swap: bool,
}

fn sanitize_key(s: &str) -> String {
    s.chars()
        .map(|c| if c.is_ascii_alphanumeric() || c == '_' || c == '-' { c } else { '_' })
        .collect()
}

pub fn lookup_model(spec: &str) -> Result<ResolvedModel> {
    if let Some(m) = MODELS.iter().copied().find(|m| m.key == spec) {
        return Ok(ResolvedModel {
            key: m.key.to_string(),
            provider: m.provider.to_string(),
            model_id: m.model_id.to_string(),
            baseline_json: m.baseline_json.to_string(),
            skip_warm_swap: m.skip_warm_swap,
        });
    }
    if let Some((provider, model_id)) = spec.split_once('/') {
        let provider = provider.trim();
        let model_id = model_id.trim();
        if provider.is_empty() || model_id.is_empty() {
            bail!("invalid provider/model spec '{spec}'; expected '<provider>/<model_id>'");
        }
        return Ok(ResolvedModel {
            key: sanitize_key(&format!("{provider}_{model_id}")),
            provider: provider.to_string(),
            model_id: model_id.to_string(),
            baseline_json: String::new(),
            skip_warm_swap: provider != "basalt",
        });
    }
    let names: Vec<_> = MODELS.iter().map(|m| m.key).collect();
    bail!(
        "unknown model '{spec}'; use a preset ({}) or '<provider>/<model_id>' (e.g. 'verda/deepseek-4-1-flash-1214')",
        names.join(", ")
    );
}

pub fn suite_filter(suite: &str) -> Option<Vec<&'static str>> {
    match suite {
        "canary" => Some(vec!["hard3_mvcc_txdb", "task6_raft_lite"]),
        "canary3" => Some(vec![
            "hard3_mvcc_txdb",
            "task6_raft_lite",
            "task8_deep_100k_bug_hunt",
        ]),
        _ => None,
    }
}

pub fn default_lpt_estimate(task_name: &str) -> f64 {
    match task_name {
        "hard2_bytecode_vm" => 278.0,
        "task4_myers_patch" => 220.0,
        "hard4_sat_cdcl" => 196.0,
        "hard3_mvcc_txdb" => 140.0,
        "task5_http11_parser" => 120.0,
        "task1_async_cache" => 110.0,
        "hard1_crdt_rga" => 100.0,
        "task8_deep_100k_bug_hunt" => 80.0,
        "task7_rbac_middleware" => 70.0,
        "task6_raft_lite" => 60.0,
        "task3_ledger_repo" => 45.0,
        "task2_mini_sql" => 40.0,
        "brutal3_ssa_regalloc" => 774.0,
        "brutal5_deadlock_select" => 583.0,
        "brutal4_pikevm_regex" => 399.0,
        "brutal1_btree_wal" => 390.0,
        "brutal2_hindley_milner" => 331.0,
        "brutal6_200k_incident" => 256.0,
        _ => 60.0,
    }
}

/// Sort tasks in Longest Processing Time first (LPT) order so stragglers start immediately.
pub fn sort_lpt(tasks: &mut [TaskSpec]) {
    tasks.sort_by(|a, b| b.est_s.total_cmp(&a.est_s));
}

/// Trigger a warm model swap on the Basalt server with a tiny 1-token completion.
pub async fn warm_swap(client: &reqwest::Client, base_url: &str, model_id: &str) -> Result<()> {
    let url = format!("{}/v1/chat/completions", base_url.trim_end_matches('/'));
    let body = json!({
        "model": model_id,
        "messages": [{"role": "user", "content": "ok"}],
        "max_tokens": 1,
        "temperature": 0.0
    });
    let resp = client
        .post(&url)
        .timeout(Duration::from_secs(120))
        .json(&body)
        .send()
        .await
        .with_context(|| format!("warm_swap POST failed for {model_id}"))?;
    if !resp.status().is_success() {
        let code = resp.status();
        let text = resp.text().await.unwrap_or_default();
        bail!("warm_swap for {model_id} returned HTTP {code}: {text}");
    }
    Ok(())
}

/// Compute Astra 6.3's pass-gated verifiable RLVR reward:
///   E_i = 0.75 * min(1, L0 / max(1, L_i)) + 0.25 * min(1, B0 / max(1, B_i))
///   R_i = 0.9 * p_i + 0.1 * 1[p_i == 1] * E_i
pub fn compute_rlvr_reward(
    passed: u32,
    total: u32,
    output_tokens: u64,
    tool_rounds: u32,
    ref_tokens: f64,
    ref_rounds: f64,
) -> f64 {
    if total == 0 {
        return 0.0;
    }
    let p = (passed as f64 / total as f64).clamp(0.0, 1.0);
    let eff = if passed == total {
        let len_term = (ref_tokens / (output_tokens.max(1) as f64)).min(1.0);
        let round_term = (ref_rounds / (tool_rounds.max(1) as f64)).min(1.0);
        0.75 * len_term + 0.25 * round_term
    } else {
        0.0
    };
    ((0.9 * p + 0.1 * eff) * 10_000.0).round() / 10_000.0
}

/// Load task prompts from the existing benchmark catalog (extended, hard, and harder_v2) and set up isolated workspaces.
pub async fn prepare_tasks(
    root: &Path,
    ws_tag: &str,
    suite_mode: &str,
    selected: Option<&[String]>,
    baseline_elapsed: &HashMap<String, f64>,
    create_workspaces: bool,
) -> Result<Vec<TaskSpec>> {
    let py = r#"
import contextlib, json, sys
from pathlib import Path
root = Path(sys.argv[1])
ws_tag = sys.argv[2]
suite_mode = sys.argv[3]
create_ws = sys.argv[4] == "1"
out = []
with contextlib.redirect_stdout(sys.stderr):
    if suite_mode == "harder_v2":
        sys.path.insert(0, str(root / "bench_harder_v2"))
        import setup_harder_v2 as v2_setup
        import run_harder_v2 as v2
        if create_ws:
            v2_setup.setup_all([ws_tag])
        for name, prompt in v2.TASKS:
            out.append({"suite": "harder_v2", "name": name, "prompt": prompt, "cwd": str(root / "bench_harder_v2" / "workspaces" / ws_tag / name), "timeout_s": 720})
    elif suite_mode == "brutal":
        sys.path.insert(0, str(root / "bench_brutal"))
        import setup_brutal_gauntlet as br_setup
        import run_brutal_gauntlet as br
        if create_ws:
            br_setup.setup_all([ws_tag])
        for name, prompt in br.TASKS:
            out.append({"suite": "brutal", "name": name, "prompt": prompt, "cwd": str(root / "bench_brutal" / "workspaces" / ws_tag / name), "timeout_s": 900})
    else:
        sys.path.insert(0, str(root / "bench_extended"))
        sys.path.insert(0, str(root / "bench_hard"))
        import setup_extended_bench as ext_setup
        import run_extended_bench as ext
        import setup_hard_gauntlet as hard_setup
        import run_hard_gauntlet as hard
        if create_ws:
            ext_setup.setup_all([ws_tag])
            hard_setup.build_all([ws_tag])
        for name, prompt in ext.TASK_PROMPTS:
            out.append({"suite": "extended", "name": name, "prompt": prompt, "cwd": str(root / "bench_extended" / "workspaces" / ws_tag / name), "timeout_s": 600})
        for name, prompt in hard.TASKS:
            out.append({"suite": "hard", "name": name, "prompt": prompt, "cwd": str(root / "bench_hard" / "workspaces" / ws_tag / name), "timeout_s": 720})
print(json.dumps(out))
"#;
    let out = Command::new("python3")
        .arg("-c")
        .arg(py)
        .arg(root)
        .arg(ws_tag)
        .arg(suite_mode)
        .arg(if create_workspaces { "1" } else { "0" })
        .output()
        .await
        .context("failed to run workspace setup bridge")?;
    if !out.status.success() {
        bail!(
            "workspace setup failed: {}",
            String::from_utf8_lossy(&out.stderr)
        );
    }

    #[derive(Deserialize)]
    struct RawTask {
        suite: String,
        name: String,
        prompt: String,
        cwd: PathBuf,
        timeout_s: u64,
    }

    let raw: Vec<RawTask> = serde_json::from_slice(&out.stdout)
        .context("failed to parse task catalog JSON from setup bridge")?;

    let mut tasks: Vec<TaskSpec> = raw
        .into_iter()
        .filter(|t| match selected {
            Some(sel) => sel.iter().any(|s| s == &t.name),
            None => true,
        })
        .map(|t| {
            let est_s = baseline_elapsed
                .get(&t.name)
                .copied()
                .unwrap_or_else(|| default_lpt_estimate(&t.name));
            TaskSpec {
                suite: t.suite,
                name: t.name,
                prompt: t.prompt,
                cwd: t.cwd,
                timeout_s: t.timeout_s,
                est_s,
            }
        })
        .collect();

    sort_lpt(&mut tasks);
    Ok(tasks)
}

/// Run the hidden pytest grader for a completed task workspace.
pub async fn grade_task(root: &Path, suite: &str, task_name: &str, cwd: &Path) -> Result<GradeResult> {
    let py = r#"
import json, sys
from pathlib import Path
root, suite, tname, cwd = Path(sys.argv[1]), sys.argv[2], sys.argv[3], Path(sys.argv[4])
if suite == "harder_v2":
    sys.path.insert(0, str(root / "bench_harder_v2"))
    import run_harder_v2 as v2
    g = v2.grade_task(cwd, tname)
elif suite == "brutal":
    sys.path.insert(0, str(root / "bench_brutal"))
    import run_brutal_gauntlet as br
    g = br.grade_task(cwd, tname)
elif suite == "extended":
    sys.path.insert(0, str(root / "bench_extended"))
    import run_extended_bench as ext
    g = ext.grade_task(cwd, tname)
else:
    sys.path.insert(0, str(root / "bench_hard"))
    import run_hard_gauntlet as hard
    g = hard.grade_task(cwd, tname)
print(json.dumps({
    "passed": int(g["passed"]),
    "failed": int(g["failed"]),
    "errors": int(g["errors"]),
    "total": int(g["total"]),
    "output_tail": str(g.get("output_tail", ""))[-800:],
}))
"#;
    let mut cmd = if systemd_scope_available() {
        let mut c = Command::new("systemd-run");
        c.args([
            "--user",
            "--scope",
            "--quiet",
            "-p",
            "MemoryMax=2G",
            "-p",
            "MemorySwapMax=0",
            "-p",
            "OOMPolicy=continue",
            "-p",
            "TasksMax=128",
            "--",
            "python3",
            "-c",
            py,
        ]);
        c
    } else {
        let mut c = Command::new("python3");
        c.arg("-c").arg(py);
        c
    };
    let out = cmd
        .arg(root)
        .arg(suite)
        .arg(task_name)
        .arg(cwd)
        .output()
        .await
        .with_context(|| format!("failed to grade {task_name}"))?;
    if !out.status.success() {
        bail!(
            "grader failed for {task_name}: {}",
            String::from_utf8_lossy(&out.stderr)
        );
    }
    serde_json::from_slice(&out.stdout).context("failed to parse grade JSON")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn lpt_orders_longest_tasks_first() {
        let mut tasks = vec![
            TaskSpec {
                suite: "extended".into(),
                name: "task6_raft_lite".into(),
                prompt: String::new(),
                cwd: PathBuf::new(),
                timeout_s: 600,
                est_s: 60.0,
            },
            TaskSpec {
                suite: "hard".into(),
                name: "hard2_bytecode_vm".into(),
                prompt: String::new(),
                cwd: PathBuf::new(),
                timeout_s: 720,
                est_s: 278.0,
            },
            TaskSpec {
                suite: "hard".into(),
                name: "hard3_mvcc_txdb".into(),
                prompt: String::new(),
                cwd: PathBuf::new(),
                timeout_s: 720,
                est_s: 140.0,
            },
        ];
        sort_lpt(&mut tasks);
        let names: Vec<&str> = tasks.iter().map(|t| t.name.as_str()).collect();
        assert_eq!(names, vec!["hard2_bytecode_vm", "hard3_mvcc_txdb", "task6_raft_lite"]);
    }

    #[test]
    fn rlvr_reward_gates_efficiency_on_full_pass() {
        let partial = compute_rlvr_reward(11, 12, 1000, 2, 15000.0, 10.0);
        let full_slow = compute_rlvr_reward(12, 12, 30000, 20, 15000.0, 10.0);
        let full_fast = compute_rlvr_reward(12, 12, 10000, 8, 15000.0, 10.0);
        assert!(partial < full_slow, "full pass must always outrank partial pass");
        assert!(full_slow < full_fast, "faster full pass must outrank slower full pass");
        assert_eq!(full_fast, 1.0);
    }

    #[test]
    fn lookup_supports_presets_and_provider_model_pairs() {
        let preset = lookup_model("deepseek_41_flash").unwrap();
        assert_eq!(preset.provider, "verda");
        assert_eq!(preset.model_id, "deepseek-4-1-flash-1214");
        assert!(preset.skip_warm_swap);

        let custom = lookup_model("openai/gpt-6.2-sol").unwrap();
        assert_eq!(custom.provider, "openai");
        assert_eq!(custom.model_id, "gpt-6.2-sol");
        assert_eq!(custom.key, "openai_gpt-6_2-sol");
        assert!(custom.skip_warm_swap);

        let local = lookup_model("basalt/custom-local").unwrap();
        assert_eq!(local.provider, "basalt");
        assert!(!local.skip_warm_swap);
    }
}
