# Original e1/e2 generation evidence

This mechanical evidence stage preserves the four original Actions ZIPs without
changing their bytes. The independent reader source is parent
`d82cbcd834782f474c29f0ec178dcee552225e92` (#7870). Neither original generator
branch moved and no generator, task, model, or Docker execution was repeated.

## Original outcomes

| Observation                             | e1                                                                                                 | e2                                                                                                 |
| --------------------------------------- | -------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| Run                                     | [46661064588](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46661064588) | [46668302645](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46668302645) |
| Job                                     | 142690416966                                                                                       | 142716211739                                                                                       |
| Source                                  | 01e2443c7c5cc826c26dac862640ebbe3aac9d76                                                           | 5c090077e2226d3da92eae2d91ee97da7c7cf725                                                           |
| Result                                  | FAILED                                                                                             | Official generation qualified; no task execution                                                   |
| Original evidence members / manifest    | 190 / 189                                                                                          | 660 / 659                                                                                          |
| Actual selected Git sources             | 32                                                                                                 | 34                                                                                                 |
| Fixed wheels downloaded and retained    | 53                                                                                                 | 53                                                                                                 |
| Installed packages verified before stop | 10                                                                                                 | 53                                                                                                 |
| Installed payload hashes verified       | 444                                                                                                | 6,682                                                                                              |
| Actual installed script bodies retained | 0                                                                                                  | 4                                                                                                  |
| Official TestSpec calls                 | 0                                                                                                  | 11                                                                                                 |

The e1 verifier rejected the standard `dill .data/scripts/get_gprof` installation
mapping. All 53 downloads and installation costs remain part of that failed
attempt. No installed script body was retained in e1; wheel source bytes are
not relabeled as its missing installed bytes.

The e2 correction followed the actual pip 24.3.1 script mapping and shebang
transformation. Its 12 physical file controls passed without executing fixture
scripts. All 6,682 installed payload records are original observed hashes bound
to the fixed wheels. Only four actual installed script bodies are retained and
independently compared byte for byte. Their fixed wheels have no conflicting
console or GUI entrypoint wrappers.

The readback also verifies 97 unchanged official source files, all eleven fixed
row identities and generated artifacts, five real resource HTTP spans including
the original 404, and 1,347 loaded module bindings covering 1,269 distinct paths.
Original e2 source before and after final formatting is identical. E1 did not
reach source-after collection.

## Costs and limits

The full integer receipts are in `READBACK_CANONICAL.json.gz`. Times below are
observations from these two runs, not a performance comparison.

| Scope                              |   e1 seconds |   e2 seconds |
| ---------------------------------- | -----------: | -----------: |
| Whole driver wall                  | 10.596158754 | 15.892703052 |
| Driver self CPU                    |  0.658917537 |  0.592448130 |
| Waited commands user CPU           |  7.003528000 |  9.416941000 |
| Waited commands system CPU         |  0.630704000 |  1.488803000 |
| Install all 53 wheels wall         |  3.509891865 |  2.504471485 |
| Official generator subprocess wall |   Not called |  3.305562763 |

E2's eleven actual function spans total 0.680465553 wall seconds. Its five live
resource requests total 0.679214234 wall seconds and 7,306 response-body bytes.
Those spans are nested inside row, generator and driver time and must not be
added again. Each attempt downloaded 87,765,809 wheel bytes; both attempts count.
Action checkout/bootstrap and physical remote/container costs are outside this
process measurement scope. The installer log preserves the actual
cargo-binstall fallback; this evidence does not claim all transitive bootstrap
tools were preregistered.

All eleven outcomes are generated objects and strings. Mutable image tags,
actual producer patches and physical execution owners were not qualified by
these runs. Task, Docker, model, training, adoption and payment execution remain
zero or false. The fixed next harness fixture remains original panel row 1957,
`Project-MONAI__MONAI-3837`, without replacement after an execution refusal.

## Custody history

`OBSERVATION_HISTORY.json` distinguishes original Actions runs, successful Mac
reads, failed Mac transport, the lost first local transient directory, and the
later complete local observations. The first HTTP 403 cause remains UNKNOWN;
its limited retained error is not a full HTTP response archive. A later MCP
read timeout is not recorded as a successful transfer.

The original access-time reader source is preserved in a gzip container. Its
transient failure log and first successful transient report are unavailable
after the executor reset and are not reconstructed. The subsequent local
report and canonical reader report are separate preserved outputs. The
canonical source differs from the preceding successful reader only by removal
of one final blank line; it independently read the same four original byte
identities before the final source formatter.

Every gzip container was decompressed with the standard library and compared
with its exact raw byte identity. `IDENTITY.json` records both identities.
The five earlier stored gzip objects are preserved with their original Git
blob identities. Private download URLs, anonymous tokens and account metadata
are not included.

To reproduce this readback, place the four ZIPs and the reader in a new owned
directory, then recover `GENERATION_INPUTS.json`, `E1_SOURCE_PINS.json` and
`E2_SOURCE_PINS.json` from their gzip containers. The reader creates a new
`INDEPENDENT_READBACK.json` and refuses to overwrite it. It never imports or
executes the archived source or generated programs.
