# Bounded Uniform formatter execution

## Observed result

Actual `just fmt` exited **0** in `pocket4:/home/alex/work/cell-fcf2-journal-20261223/codex-rs` using the existing PATH. Runtime job: `1a2a1979f26-d253-10a3c`; authoritative durable job state is `succeeded`, with complete stdout/stderr. The formatter itself emitted no output and took 0.361232 seconds.

The worktree HEAD was `e55140041978c97454b0ba0d66f7b6b833e97850`. Its `justfile` and `scripts/format.py` exactly matched the current `cell-latest` copies by SHA256. No formatter code or configuration was modified.

## Scope and limits

The three new research Python files and `PROTOCOL.json` were copied byte-for-byte to the corresponding research directory in this already authorized task-owned worktree. That directory did not previously exist. The source copies in `cell-latest` and all historical research source files were not modified.

The repository formatter's actual selection code returned **no formatter group for these four research files**. Python selection is limited to `sdk/python`, `scripts`, and `.github`. Research Python status is **`not-selected`**; this is **not a Python formatting or lint pass**. The JSON file likewise has no selected formatter. Existing changed journal Rust files formed the only selected group, comprising five direct rustfmt commands. No tests were run.

All four copied candidate SHA256 values were identical before and after `just fmt`. All five pre-existing changed journal files were also byte-identical before and after. Both formatter/configuration hashes were unchanged. The scientific experiment, its cloud source freeze, and its results were not changed by this task.

## Artifacts

- `LOCAL_SOURCE.json`: exact local source sizes/hashes and formatter hashes before copying.
- `LOCAL_AFTER.json`: local source recheck after formatter execution.
- `RESULT.json`: remote process-produced JSON, including scope, per-command selection, versions, PATH, and before/after hashes.
- `EXECUTION.json`: durable runtime job receipt and authoritative final process status.
- `fmt.stdout.log`, `fmt.stderr.log`: actual formatter output (both empty).
- `job.stdout.log`, `job.stderr.log`: complete wrapper process logs.
- `REMOTE_RUN.py`: exact source-transport and formatter wrapper script; it does not run tests or research experiments.
- `PREFLIGHT_*.json`: original remote read-only preflight receipts.

Tool versions: just 1.58.0; rustfmt 1.9.0-stable (ac68faa20c, 2026-05-25); Python 3.14.4. Ruff/uv were not invoked.

