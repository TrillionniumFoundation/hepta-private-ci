# Owned-process preparation evidence

These four original ZIPs each contain all 31 members and their 30-entry manifest, the two actual source files, complete original command output and exact process result. No task, model, Docker or network call occurred in these controls. All archives were read back byte for byte before their Git blobs were saved.

| Archive                                |  Bytes | SHA256                                                             | Actual outcome |
| -------------------------------------- | -----: | ------------------------------------------------------------------ | -------------- |
| COMMAND_CONTROLS_FIRST.zip             | 22,633 | `0f3a053d8f96fa44b1da0300f2859025b9fbf06bb71dfa4d407a6a093ade6592` | 6 PASS         |
| COMMAND_CONTROLS_WNOWAIT.zip           | 23,276 | `40f682127ad5bbe250a2db8790e9c3491765c1ace8136b545b4cd3920cda08c1` | 6 PASS         |
| COMMAND_CONTROLS_SIGNAL_PERMISSION.zip | 23,657 | `44052618a707e37bf7d555ff0a232bf1111c073f73f8878ec5eff0f45c373891` | 6 PASS         |
| COMMAND_CONTROLS_FINAL_DEADLINE.zip    | 23,619 | `360c10da05e6cbcd003a9816a58983e4ad90737154bfe8599a634d532561db3c` | 6 PASS         |

The first source consumed the leader's `wait4` status before an inherited pipe necessarily ended. A later independent source review identified that a subsequent numeric process-group signal lacked a retained leader identity. The second source uses real `waitid` with `WNOWAIT` to observe exit while preserving the unreaped leader until EOF or cleanup. The original first pass was not overwritten or treated as evidence that this missing invariant held.

A further source review found a possible asynchronous signal between the final normal `wait4` return and its bookkeeping flag. The third source clears its permission to signal the group before that final reap. The same six ordinary controls passed on this source; no PID-reuse attack or fabricated container test was performed. The earlier sources and results remain intact.

The fourth source also checks the individual command deadline after the final reap and before declaring completion. A child observed late can retain its real zero exit code while the command is rejected for exceeding its own budget. It does not signal an already reaped leader. The same six controls passed without changing their budgets or denominator.

The controls cover real normal output and wait4 observation, nonzero exit, signal exit, deadline cleanup, the retained output limit, and a parent that exits zero while its inherited pipe remains unfinished. They do not prove all host descendants are reaped, cross-host metering, container shutdown, task correctness, model learning or useful-work eligibility.
