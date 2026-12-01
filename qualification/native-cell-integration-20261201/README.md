# Main-preserving native Cell integration candidate

This candidate joins the separately reviewed native Cell source/trainer/consumer path, actual signed ObjectiveStart capture and explicitly authorized Memory Replay, plus the Skills and PTY fixes and the HTTP TLS fixture ordering correction. It keeps the repository's current main `b738c187` and all of its existing commits.

Two real Git merge-tree preparations composed the source. The first joined dense, Skills, PTY and linear-router research without conflicts. The second joined the actual capture/Replay bridge and TLS correction; only agentd's module/export file required automatic text merging. Its exact output was independently reproduced by applying the known source patch to the already integrated file. GitHub's reconstructed tree matches the native Git tree exactly: `494b8f31f970503837d0060f74e01d0cdf214f31`. This is an isolated integration branch, with no main merge.

## Exact component sources

| Component | Integrated head | Separately observed scope |
| --- | --- | --- |
| Dense source, native training session and cold consumer | `6bd7fa074846b7f322da618dd7a85d4495e54c72` | Six methods passed on original pre-tool a755 source; final tool output kept separately |
| Objective capture and Memory Replay | `93b8724bf6034b96ab0b31a389287951b4fe25b4` | Four real socket/owner methods passed on original 3fff source; 219 other lib methods filtered; then fix/format |
| Skills ancestor-marker fixture | `e4897f46c88b9557cd6d4431a8d751d940dd248c` | Exact current source: 175/175 passed, zero skipped, unchanged tooling output |
| PTY writer-close behavior | `d85f0346c006da6567e78606b7892d8245b0ddd9` | Native Linux coverage and real Intel/ARM PTY targets passed; separate ARM evidence/HTTP failures retained |
| Input-conditioned linear-router research | `6c268010bb34198b89723f32738c968ea856de3e` | Both exact original b45 executions completed; all 56 candidates failed the unchanged learning gate |
| TLS fixture startup ordering | `5bb433bbd561d595d4543648a2862bd04360c6f2` | Initial exact-source Linux/ARM qualification pending |

The table does not add overlapping component counts or claim that they qualify this combined source. Each qualification source epoch and actual post-tool output remain distinct.

## Combined-source gate

The new narrowly scoped workflow runs the complete original test sets for `codex-hepta-neuron`, `codex-hepta-agentd`, `codex-skills-extension`, `codex-utils-pty` and `codex-http-client` together. There is no test-name filter. Linux and the repository's existing macOS ARM platform each use two build jobs, two test threads and zero retries. Existing test-specific deadlines, assertions and platform conditions remain intact. Counts and skips are taken from the actual logs.

Each run checks out and binds the exact candidate head, records its full Git tree and relevant source hashes, then performs the package tests, scoped fix, explicit-main-base format and diff check. After every command or guard outcome, the runner records the combined staged/unstaged binary diff, a separate index diff, changed paths and all actual changed or untracked source. Changes outside the five allowed package roots are retained before failing the gate; deletions and symbolic-link targets are recorded without following links. Preservation errors cannot replace an original command failure or turn a failed gate into a success. Commands use an owned process group; timeout or interruption kills that group and waits for its leader before sealing logs. This does not claim to capture an external supervisor's SIGKILL or descendants that deliberately escape the owned process group. No manual tests run after fix/format. Normal repository-wide checks remain separate.

The initial `9fecc1e6185534c283fba5dc2e1bdc097132eb38` runner selected `codex-skills`, while the changed fixture lives in `codex-rs/ext/skills` and declares `codex-skills-extension`. Its actually observed Linux result of 690 passing and 6 skipped methods belongs to that original package selection. It does not qualify the changed Skills extension. The corrected package mapping is shared by command selection, source hashing and the tooling boundary; workflow paths and COMPOSITION.json record the same scope. Corrected native counts require a separate run on the corrected exact head.

`run_controls.py` independently exercises real failing and timed-out child processes against small temporary Git repositories. It checks evidence preservation, outside-root mutations, preservation failure propagation and process-group termination. It runs no Rust package tests and never substitutes for the combined native gate.

The code still requires explicit capture setup and existing purpose/workspace/model permissions. The capture represents authenticated historical objective input, not a full third-party teacher trajectory. Dense input/model encoding, useful generalization, automatic graph growth and production learning rewards remain separate open questions. Research results and runtime authority remain DENY_ALL; combining the code does not activate an adopted model or a production network.
