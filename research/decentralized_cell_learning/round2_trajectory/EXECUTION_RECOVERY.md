# Execution plumbing observations

The initial HeptaRuntime `h.process_start` source upload on host `main` used the
stable key `hepta-dcl-round2-teacher-install-v1-13e483-20261227`. It returned a
tool error after a long wait. Its remote effect is unknown. No new-key retry or
remote teacher execution has been submitted. A small read-only `file_info`
probe also stalled; its local waiting future was stopped. This is not evidence
that the remote files are absent. Reconcile the original key/path before use.

The current workspace has an existing authenticated Codex CLI
`0.172.0-alpha.2`, executable SHA256
`b8c20a7af7f4608bd02dea61981fa42de10e49101ae19bfa9bff1ed6bc400ec0`.
The first local smoke episode exited 1 before emitting any JSON event. The
capture retained its exact counters and input/source hashes under
`results/smoke-local-1`. A bounded diagnostic repetition also emitted zero
events and identified an app-server initialization failure: the default SQLite
state and log location under `/home/agent/.codex` is read-only. No teacher
demonstration or training sample was produced in either attempt.

The existing repository config schema documents `sqlite_home` and `log_dir`
as runtime state/log destinations. The capture adapter now accepts an optional
task-owned `--state-directory` and passes only those two documented options.
It keeps the original CODEX_HOME, credentials, model selection, user config,
rules, requirements and read-only sandbox. It does not suppress config/rules,
persist trust, bypass approval, or change protected storage permissions. Existing
configuration requirements still apply. The original capture source is retained
with the failed first run. These changes affect execution plumbing only; the
fixed task, split, feature, prompt and scientific selection rules are unchanged.
