# Actual combined-runner failure-preservation controls

This record qualifies the runner changes in PR #7757 on exact source **290e36f680bf0d90245f1a8f77af051a8106bd34**. It does not run or qualify any Rust package.

## Actual execution

Accepted desktop job **1a22f57b1cf-4d5a-358** completed with exit 0. A new isolated checkout under /tmp/hepta-combined-runner-controls-20261201-d965 was used; the root integration workspace and branch were untouched. Both Python sources parsed successfully, the checkout was clean and exact, and all five mapped Cargo.toml package names were checked from their actual Git objects.

Five controls passed in **3.7242779340595007 seconds**; clone, materialization, package-name checks and controls took **41.5862086659763 seconds**.

| Control | Actual observations |
| --- | --- |
| Failing child mutation | A real Python child changed an allowed Rust-path fixture, an outside-root file, binary bytes, a staged file, an untracked file, a deletion and a symbolic link, then exited 23. The exact current bytes, HEAD binary patch, index diff and deletion/link metadata were preserved; the original RuntimeError survived. |
| Outside-root guard | The real mutation child exited 0; the actual runner guard rejected its outside-root mutation. Its original ValueError survived and all changes were saved before propagation. |
| Timeout and descendants | A real leader spawned a real descendant that would write after two seconds. The one-second runner timeout returned 124. Both PIDs were absent, the delayed file never appeared, and the sealed log was byte-identical after an additional 2.2 seconds. |
| Preservation failure with primary error | A real file at the output-directory path forced FileExistsError. The original ValueError survived, the secondary error was recorded, and status remained incomplete. |
| Preservation failure after command success | The same real I/O failure caused a new preservation error to propagate; status remained incomplete. A successful command sequence could not hide missing evidence. |

The two EVIDENCE_PRESERVATION_ERROR lines in the raw control log are expected observations from the last two negative controls. They are not hidden failures.

Runner SHA256: **45c1818501555979749acadb3c967ad751cbe91d3e894e08230442381cb2aad0**. Control source SHA256: **5618c027c20763ea44d4fdcfb8fbb64f1b952cf277247dd7948f7e71b683f8a9**.

## Correct package selection

The actual package map is codex-hepta-neuron → codex-rs/hepta-neuron; codex-hepta-agentd → codex-rs/hepta-agentd; codex-skills-extension → codex-rs/ext/skills; codex-utils-pty → codex-rs/utils/pty; and codex-http-client → codex-rs/http-client. The map drives command selection, source hashing and the tooling boundary. The workflow path filter and composition record use the same Skills extension path.

The original 9fecc integration's 690 passing and 6 skipped Linux methods used codex-skills instead of codex-skills-extension. Those counts remain evidence of that original selection and are not transferred to the corrected five-package source. Corrected native qualification is a separate gate.

## Raw archive

[RUNNER_CONTROLS.tar.xz](RUNNER_CONTROLS.tar.xz) was produced by accepted desktop job **1a22f59da0b-4d5a-363**, exit 0.

- Bytes: **14760**
- Members: **54**
- SHA256: **503a413033cd8cf9e18312bc2f28f14b7530ae0e79bd97a80da41afd4d2edc12**
- Git blob: **c5bd82cef1a9d00495941c452e04d908aa137c58**

The archive contains complete setup/control logs, actual command/status metadata, original operator code, exact runner/control source, per-case diffs and changed-source bytes, execution records and manifests. Temporary Git object stores are omitted; their fixture setup and all mutations are defined in the retained control source.

These controls address the identified failure paths. They do not guarantee recovery from SIGKILL, follow descendants that deliberately escape the owned process group, prove complete evidence after a filesystem itself fails, or imply any Rust model/runtime adoption or learning result.
