# Durable Circuit completion replay

This change moves the existing exact-completion readback before terminal and lease-expiry checks. The complete persisted owner fence is still required first. A replay returns the existing activation, no newly created successor, and the run's current state. It neither renews authority nor performs a new state transition. Different completion evidence still conflicts; a new completion still requires a live run and both leases.

The three integration tests cover all four exit outcomes, reopen, run and Fleet lease boundaries, conflicting completion evidence, five owner identity fields, refusal of new work after expiry, and replay of an earlier nonterminal completion without duplicating its successor.

## Qualification

The scoped workflow uses the full repository checkout and original `just test` runner. It first substitutes only the pinned original production file into the candidate checkout, keeping the same tests. Exactly two specified replay failures and one successful expiry refusal are required; build errors do not count as reproduction. It restores the candidate in `finally`, runs the complete automation crate with all targets, then fix and format, with no later test rerun. A dirty formatted source fails qualification and preserves the exact diff for a new Git epoch.

At initial publication, hosted validation has not yet completed. LOCAL_ATTEMPTS.json records interrupted local builds and the loss of their raw logs after the executor was replaced. These attempts provide no test-pass credit.

## Remaining boundaries

This closes only durable completion readback once qualified. It does not provide recovery for an expired Claimed activation, bind Effect completions to an actual authorized TaskFlow dispatch, verify external Fleet authority, or demonstrate learned topology or useful training.

## First hosted attempt

Run [46575974028](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46575974028) compiled and ran the original-source baseline: 1 pass and the two intended StaleFence failures. Qualification then failed because local-profile JUnit reporting was disabled and the script used the Cargo target directory instead of the Nextest workspace store. Candidate all-targets testing and fix/fmt were not reached. The original archive and all six relevant failed-job logs are preserved in `failed-46575974028/`.

[CI_FAILURES.md](CI_FAILURES.md) records both report-configuration defects, the separate formatting/Clippy failures, and the narrow repair. The repair enables the requested report, preserves every test gate, formats the Rust files, returns the helper's Result to its test callers, and refreshes the source pins. New hosted qualification remains required; neither the original failed run nor an interrupted local build is counted as a candidate pass.
