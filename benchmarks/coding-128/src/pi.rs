//! Async `pi --mode json` runner with per-turn LLM and per-tool timing instrumentation.

use anyhow::{Context, Result};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::collections::BTreeMap;
use std::path::Path;
use std::process::{Command as StdCommand, Stdio};
use std::sync::OnceLock;
use std::sync::atomic::{AtomicU64, Ordering};
use std::time::{Duration, Instant};
use tokio::io::{AsyncBufReadExt, AsyncReadExt, BufReader};
use tokio::process::Command;

static WORKER_UNIT_SEQ: AtomicU64 = AtomicU64::new(1);
static SYSTEMD_SCOPE_OK: OnceLock<bool> = OnceLock::new();

/// Probe once whether `systemd-run --user --scope` works on this host (Linux systemd user manager).
pub fn systemd_scope_available() -> bool {
    *SYSTEMD_SCOPE_OK.get_or_init(|| {
        StdCommand::new("systemd-run")
            .args(["--user", "--scope", "--quiet", "--", "true"])
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .status()
            .map(|s| s.success())
            .unwrap_or(false)
    })
}

#[derive(Debug, Default, Clone, Serialize, Deserialize)]
pub struct ToolStat {
    pub count: u32,
    pub total_s: f64,
    pub max_s: f64,
}

#[derive(Debug, Default, Clone, Serialize, Deserialize)]
pub struct PiStats {
    pub turns: u32,
    pub tool_calls: u32,
    pub output_tokens: u64,
    pub input_tokens: u64,
    pub cache_read_tokens: u64,
    pub first_event_s: Option<f64>,
    pub first_assistant_s: Option<f64>,
    pub llm_active_s: f64,
    pub tool_total_s: f64,
    pub other_overhead_s: f64,
    pub tool_breakdown: BTreeMap<String, ToolStat>,
    pub llm_tok_s: f64,
    pub wall_tok_s: f64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct TraceTurn {
    pub turn_index: u32,
    pub t_start_s: f64,
    pub t_end_s: f64,
    pub output_tokens: u64,
    pub input_tokens: u64,
    pub cache_read_tokens: u64,
    pub thinking: String,
    pub text: String,
    pub tool_calls: Vec<Value>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ToolTraceEvent {
    pub tool_call_id: String,
    pub tool_name: String,
    pub duration_s: f64,
    pub is_error: bool,
    pub output_preview: String,
}

#[derive(Debug)]
pub struct PiRunOutcome {
    pub returncode: i32,
    pub elapsed_s: f64,
    pub stats: PiStats,
    pub stderr_tail: String,
    pub trace_turns: Vec<TraceTurn>,
    pub tool_events: Vec<ToolTraceEvent>,
}

/// Stateful event tracker for streaming `pi --mode json` lines.
/// Separated from subprocess I/O so it can be unit-tested cleanly with `cargo test`.
#[derive(Default)]
pub struct PiEventTracker {
    turns: u32,
    tool_calls: u32,
    output_tokens: u64,
    input_tokens: u64,
    cache_read_tokens: u64,
    llm_active_s: f64,
    asst_start_s: Option<f64>,
    first_event_s: Option<f64>,
    first_assistant_s: Option<f64>,
    active_tools: BTreeMap<String, (String, f64)>,
    tool_breakdown: BTreeMap<String, ToolStat>,
    capture_trace: bool,
    trace_turns: Vec<TraceTurn>,
    tool_events: Vec<ToolTraceEvent>,
}

impl PiEventTracker {
    pub fn with_trace(capture_trace: bool) -> Self {
        Self {
            capture_trace,
            ..Self::default()
        }
    }
    pub fn on_line(&mut self, line: &str, now_s: f64) {
        let trimmed = line.trim();
        if !trimmed.starts_with('{') {
            return;
        }
        if self.first_event_s.is_none() {
            self.first_event_s = Some(round3(now_s));
        }
        let Ok(ev) = serde_json::from_str::<Value>(trimmed) else {
            return;
        };
        let Some(etype) = ev.get("type").and_then(Value::as_str) else {
            return;
        };

        match etype {
            "message_start" => {
                if role_is_assistant(&ev) {
                    self.asst_start_s = Some(now_s);
                    if self.first_assistant_s.is_none() {
                        self.first_assistant_s = Some(round3(now_s));
                    }
                }
            }
            "message_end" => {
                if role_is_assistant(&ev) {
                    self.turns += 1;
                    let t_start = self.asst_start_s.take().unwrap_or(now_s);
                    self.llm_active_s += (now_s - t_start).max(0.0);
                    let mut turn_out = 0u64;
                    let mut turn_in = 0u64;
                    let mut turn_cr = 0u64;
                    if let Some(usage) = ev.pointer("/message/usage") {
                        turn_out = read_u64(usage, &["output", "outputTokens", "completion_tokens"]);
                        turn_in = read_u64(usage, &["input", "inputTokens", "prompt_tokens"]);
                        turn_cr = read_u64(usage, &["cacheRead", "cache_read_input_tokens"]);
                        self.output_tokens += turn_out;
                        self.input_tokens += turn_in;
                        self.cache_read_tokens += turn_cr;
                    }
                    let mut thinking = String::new();
                    let mut text = String::new();
                    let mut calls = Vec::new();
                    if let Some(blocks) = ev.pointer("/message/content").and_then(Value::as_array) {
                        for blk in blocks {
                            if let Some(bt) = blk.get("type").and_then(Value::as_str) {
                                match bt {
                                    "toolCall" | "tool_use" => {
                                        self.tool_calls += 1;
                                        if self.capture_trace {
                                            calls.push(blk.clone());
                                        }
                                    }
                                    "thinking" if self.capture_trace => {
                                        if let Some(s) = blk.get("thinking").or_else(|| blk.get("text")).and_then(Value::as_str) {
                                            thinking.push_str(s);
                                        }
                                    }
                                    "text" if self.capture_trace => {
                                        if let Some(s) = blk.get("text").and_then(Value::as_str) {
                                            text.push_str(s);
                                        }
                                    }
                                    _ => {}
                                }
                            }
                        }
                    }
                    if self.capture_trace {
                        self.trace_turns.push(TraceTurn {
                            turn_index: self.turns,
                            t_start_s: round3(t_start),
                            t_end_s: round3(now_s),
                            output_tokens: turn_out,
                            input_tokens: turn_in,
                            cache_read_tokens: turn_cr,
                            thinking,
                            text,
                            tool_calls: calls,
                        });
                    }
                }
            }
            "tool_execution_start" => {
                let tname = ev
                    .get("toolName")
                    .or_else(|| ev.get("tool"))
                    .and_then(Value::as_str)
                    .unwrap_or("unknown")
                    .to_string();
                let tid = ev
                    .get("toolCallId")
                    .and_then(Value::as_str)
                    .map(str::to_string)
                    .unwrap_or_else(|| format!("{tname}:{}", self.active_tools.len()));
                self.active_tools.insert(tid, (tname, now_s));
            }
            "tool_execution_end" => {
                let tname = ev
                    .get("toolName")
                    .or_else(|| ev.get("tool"))
                    .and_then(Value::as_str)
                    .unwrap_or("unknown");
                let tid = ev.get("toolCallId").and_then(Value::as_str).unwrap_or("");
                let started = self.active_tools.remove(tid).or_else(|| {
                    let key = self
                        .active_tools
                        .iter()
                        .find(|(_, (n, _))| n == tname)
                        .map(|(k, _)| k.clone())?;
                    self.active_tools.remove(&key)
                });
                if let Some((name, t0)) = started {
                    let dt = (now_s - t0).max(0.0);
                    let entry = self.tool_breakdown.entry(name.clone()).or_default();
                    entry.count += 1;
                    entry.total_s = round3(entry.total_s + dt);
                    entry.max_s = round3(entry.max_s.max(dt));
                    if self.capture_trace {
                        let is_error = ev.get("isError").and_then(Value::as_bool).unwrap_or(false);
                        let raw_res = ev
                            .get("result")
                            .map(|v| v.to_string())
                            .unwrap_or_default();
                        self.tool_events.push(ToolTraceEvent {
                            tool_call_id: tid.to_string(),
                            tool_name: name,
                            duration_s: round3(dt),
                            is_error,
                            output_preview: raw_res,
                        });
                    }
                }
            }
            _ => {}
        }
    }

    pub fn finish_with_trace(self, elapsed_s: f64) -> (PiStats, Vec<TraceTurn>, Vec<ToolTraceEvent>) {
        let trace_turns = self.trace_turns;
        let tool_events = self.tool_events;
        let tool_total_s = round2(self.tool_breakdown.values().map(|v| v.total_s).sum());
        let llm_active_s = round2(self.llm_active_s);
        let other_overhead_s = round2((elapsed_s - llm_active_s - tool_total_s).max(0.0));
        let llm_tok_s = if llm_active_s > 0.05 {
            round1(self.output_tokens as f64 / llm_active_s)
        } else {
            0.0
        };
        let wall_tok_s = if elapsed_s > 0.05 {
            round1(self.output_tokens as f64 / elapsed_s)
        } else {
            0.0
        };
        let stats = PiStats {
            turns: self.turns,
            tool_calls: self.tool_calls,
            output_tokens: self.output_tokens,
            input_tokens: self.input_tokens,
            cache_read_tokens: self.cache_read_tokens,
            first_event_s: self.first_event_s,
            first_assistant_s: self.first_assistant_s,
            llm_active_s,
            tool_total_s,
            other_overhead_s,
            tool_breakdown: self.tool_breakdown,
            llm_tok_s,
            wall_tok_s,
        };
        (stats, trace_turns, tool_events)
    }

    #[cfg(test)]
    pub fn finish(self, elapsed_s: f64) -> PiStats {
        self.finish_with_trace(elapsed_s).0
    }
}

pub async fn run_pi_json(
    provider: &str,
    model_id: &str,
    thinking: &str,
    prompt: &str,
    cwd: &Path,
    timeout_s: u64,
    capture_trace: bool,
    worker_memory_max: Option<&str>,
) -> Result<PiRunOutcome> {
    let t0 = Instant::now();
    let use_systemd = worker_memory_max.is_some() && systemd_scope_available();
    let unit_name = if use_systemd {
        let seq = WORKER_UNIT_SEQ.fetch_add(1, Ordering::Relaxed);
        Some(format!("basalt-eval-{}-{seq}.scope", std::process::id()))
    } else {
        None
    };

    let mut cmd = if let (Some(mem_max), Some(unit)) = (worker_memory_max, unit_name.as_deref()) {
        let mut c = Command::new("systemd-run");
        c.args([
            "--user",
            "--scope",
            "--quiet",
            &format!("--unit={unit}"),
            "-p",
            &format!("MemoryMax={mem_max}"),
            "-p",
            "MemorySwapMax=0",
            "-p",
            "OOMPolicy=continue",
            "-p",
            "TasksMax=256",
            "--",
            "pi",
        ]);
        c
    } else {
        Command::new("pi")
    };

    if !use_systemd {
        #[cfg(unix)]
        cmd.process_group(0);
    }

    let mut child = cmd
        .args([
            "--mode",
            "json",
            "-p",
            "--no-session",
            "--no-mcp",
            "--provider",
            provider,
            "--model",
            model_id,
            "--thinking",
            thinking,
            prompt,
        ])
        .current_dir(cwd)
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .kill_on_drop(true)
        .spawn()
        .with_context(|| format!("failed to spawn `pi` in {}", cwd.display()))?;
    let child_pid = child.id();

    let stdout = child.stdout.take().context("missing pi stdout")?;
    let mut stderr = child.stderr.take().context("missing pi stderr")?;

    let stderr_task = tokio::spawn(async move {
        let mut buf = String::new();
        let _ = stderr.read_to_string(&mut buf).await;
        buf
    });

    let mut tracker = PiEventTracker::with_trace(capture_trace);
    let mut lines = BufReader::new(stdout).lines();

    let stream_fut = async {
        while let Ok(Some(line)) = lines.next_line().await {
            tracker.on_line(&line, t0.elapsed().as_secs_f64());
        }
        child.wait().await
    };

    let returncode = match tokio::time::timeout(Duration::from_secs(timeout_s), stream_fut).await {
        Ok(Ok(status)) => status.code().unwrap_or(-1),
        Ok(Err(_)) => -1,
        Err(_) => {
            cleanup_worker_descendants(unit_name.as_deref(), child_pid).await;
            let _ = child.kill().await;
            -9
        }
    };

    // Ensure no orphaned child processes remain in the worker scope or process group after pi exits.
    cleanup_worker_descendants(unit_name.as_deref(), child_pid).await;

    let stderr_full = tokio::time::timeout(Duration::from_secs(5), stderr_task)
        .await
        .ok()
        .and_then(|r| r.ok())
        .unwrap_or_default();
    let stderr_tail = tail_chars(&stderr_full, 800);
    let elapsed_s = round2(t0.elapsed().as_secs_f64());
    let (stats, trace_turns, tool_events) = tracker.finish_with_trace(elapsed_s);

    Ok(PiRunOutcome {
        returncode,
        elapsed_s,
        stats,
        stderr_tail,
        trace_turns,
        tool_events,
    })
}

async fn cleanup_worker_descendants(unit_name: Option<&str>, child_pid: Option<u32>) {
    if let Some(unit) = unit_name {
        let _ = Command::new("systemctl")
            .args(["--user", "kill", "--signal=SIGKILL", unit])
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .status()
            .await;
        let _ = Command::new("systemctl")
            .args(["--user", "stop", unit])
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .status()
            .await;
        return;
    }
    #[cfg(unix)]
    if let Some(pid) = child_pid {
        let _ = Command::new("kill")
            .args(["-s", "KILL", "--", &format!("-{pid}")])
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .status()
            .await;
    }
    #[cfg(windows)]
    if let Some(pid) = child_pid {
        let _ = Command::new("taskkill")
            .args(["/F", "/T", "/PID", &pid.to_string()])
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .status()
            .await;
    }
    #[cfg(not(any(unix, windows)))]
    let _ = child_pid;
}

fn role_is_assistant(ev: &Value) -> bool {
    ev.pointer("/message/role").and_then(Value::as_str) == Some("assistant")
}

fn read_u64(v: &Value, keys: &[&str]) -> u64 {
    keys.iter()
        .find_map(|k| v.get(*k).and_then(Value::as_u64))
        .unwrap_or(0)
}

fn tail_chars(s: &str, max_chars: usize) -> String {
    let chars: Vec<char> = s.chars().collect();
    if chars.len() <= max_chars {
        s.to_string()
    } else {
        chars[chars.len() - max_chars..].iter().collect()
    }
}

pub fn round1(x: f64) -> f64 {
    (x * 10.0).round() / 10.0
}

pub fn round2(x: f64) -> f64 {
    (x * 100.0).round() / 100.0
}

pub fn round3(x: f64) -> f64 {
    (x * 1000.0).round() / 1000.0
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn tracks_llm_and_tool_spans() {
        let mut tr = PiEventTracker::default();
        tr.on_line(r#"{"type":"message_start","message":{"role":"assistant"}}"#, 0.5);
        tr.on_line(
            r#"{"type":"message_end","message":{"role":"assistant","usage":{"output":400,"input":100,"cacheRead":900},"content":[{"type":"toolCall","name":"bash"}]}}"#,
            1.5,
        );
        tr.on_line(r#"{"type":"tool_execution_start","toolName":"bash","toolCallId":"c1"}"#, 1.6);
        tr.on_line(r#"{"type":"tool_execution_end","toolName":"bash","toolCallId":"c1"}"#, 3.1);

        let st = tr.finish(3.5);
        assert_eq!(st.turns, 1);
        assert_eq!(st.tool_calls, 1);
        assert_eq!(st.output_tokens, 400);
        assert_eq!(st.cache_read_tokens, 900);
        assert_eq!(st.llm_active_s, 1.0);
        assert_eq!(st.tool_total_s, 1.5);
        assert_eq!(st.llm_tok_s, 400.0);
        assert_eq!(st.tool_breakdown["bash"].count, 1);
    }

    #[cfg(unix)]
    #[tokio::test]
    async fn non_systemd_cleanup_kills_descendant_process_group() {
        let t0 = Instant::now();
        let mut cmd = Command::new("sh");
        cmd.args(["-c", "sleep 30 & echo $!; wait"])
            .process_group(0)
            .stdout(Stdio::piped())
            .stderr(Stdio::null());
        let mut child = cmd.spawn().unwrap();
        let pgid = child.id().unwrap();
        let stdout = child.stdout.take().unwrap();
        let mut lines = BufReader::new(stdout).lines();
        let grandchild_pid: u32 = lines.next_line().await.unwrap().unwrap().trim().parse().unwrap();

        cleanup_worker_descendants(None, Some(pgid)).await;
        let _ = child.wait().await;

        // Give the kernel a brief moment to reap the killed grandchild.
        let mut still_alive = true;
        for _ in 0..20 {
            let alive = Command::new("kill")
                .args(["-0", &grandchild_pid.to_string()])
                .stdout(Stdio::null())
                .stderr(Stdio::null())
                .status()
                .await
                .map(|s| s.success())
                .unwrap_or(false);
            if !alive {
                still_alive = false;
                break;
            }
            tokio::time::sleep(Duration::from_millis(25)).await;
        }
        assert!(!still_alive, "grandchild process {grandchild_pid} survived process-group cleanup");
        assert!(
            t0.elapsed() < Duration::from_secs(5),
            "cleanup took {:?}; expected immediate SIGKILL of sleep 30",
            t0.elapsed()
        );
    }
}
