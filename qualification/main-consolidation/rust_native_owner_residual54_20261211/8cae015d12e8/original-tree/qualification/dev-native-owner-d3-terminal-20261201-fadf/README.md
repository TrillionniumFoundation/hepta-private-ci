# D3 Linux diagnostic qualification: original failure

The original automatic run `46738735141`, job `142969669362`, failed. This evidence preserves that failure; it does not mark the native qualification successful.

The fixed qualifier is `31df130de5c5244cff52ffc1c8f8b22b59f30b6e`, tree `6c36332858d88deb790ae09925be02170a3c613b`, with diagnostic product `d124eb77381dca419a0ceba49167fe251171da82`. There was one original Ubuntu 24.04 execution and no native retry.

## Actual results

| Stage                                                        | Original result                                                                     |
| ------------------------------------------------------------ | ----------------------------------------------------------------------------------- |
| Source formatting preflight and six production binary builds | Exit 0                                                                              |
| Complete seven-package inventory                             | 1,245 cases in 43 suites: 1,227 active, 18 original/explicit ignored identities     |
| Complete seven packages                                      | 1,227 passed, zero failed, 18 skipped; all 31 required cases passed; 99.489 seconds |
| Original cross-UID protocol parent                           | One passed, two filtered; no Memory mutation in that parent                         |
| Real owner Memory serialization/revocation parent            | Zero passed, one failed, two filtered; exit 101                                     |
| Remaining two explicit parents, `just fix`, final `just fmt` | Not reached                                                                         |

All 49 frozen executable identities—six production binaries and 43 test executables—remained equal after each reached native phase. The actual 510,480-byte issuer executable is retained in the original archive. Other executable bytes are not archived. Initial build identities are recorded separately from the freeze after the complete inventory build.

## What the diagnostic failure established

The two original synthetic inputs and both results were retained before the fixture propagated its failure. In logical input order, their static errors were:

1. `dev_native_record.stage.before_begin.host_state`.
2. `dev_native_record.stage.after_memory_return.generation`.

That order identifies the two submitted inputs; it is not a claimed order of concurrent completion.

The fixture reported the same checked owner head before and after stopping Agentd: revision 4, Pending RememberNativeRecord, with only the earlier Bootstrap ACK. It confirmed Agentd stopped and then inspected temporary copies of the Memory database family.

The old database copy was empty. The active recovered database copy had one source, one Memory row, and no graph nodes or edges. Its sole revision-1 Memory row was provisional and its content SHA matched the second original synthetic input. This is direct retained evidence of a stored row in that execution, while the record ACK remained unconfirmed and the owner stayed Pending.

The raw database copies were deleted and are not archived. The original signed owner response bytes are not archived; the retained head was verified by the original fixed fixture. No complete canonical cut was computed by this observer. The earlier D2 executions remain separate, and their commit outcome remains unknown.

## Original custody and source comparison

The original artifact is `15536899472`: 2,764,774 bytes, SHA-256 `4590ee3cd5bb8cbf58f9ea610e6865596900e38dbc82367ec0d07a36e989c271`, Git blob `598ff73f9c76a90bd224ea3f07555e4b9632104d`. All 600 members and 597 manifest entries were read and checked.

The independent saved-artifact reader matched all 553 declared and retained source files against the actual fixed Git tree's blob identities and sizes, and checked all 76 source pins. The full tree metadata response had 12,760 entries and was not truncated. This is the selected source scope, not a claim to retain every repository file or every dependency's executable bytes.

The full original job log contains 167,282 bytes in 1,610 lines. The original decoded log, final readback, fixed selected Git metadata, network-reader records, API snapshots, and transfer receipts are preserved in lossless gzip containers. `CONTAINERS.json` records both compressed and exact original byte identities. Signed artifact URLs and credentials are not retained.

The fixed readback reader completed once with exit zero. It read saved bytes only and did not run any archived code, model, native test, fixture, or Memory mutation. Its successful readback verifies the recorded failure; it does not turn that failure into a pass.

To reproduce the readback, decompress `SOURCE_GIT_INPUT.json.gz` into a new `SOURCE_GIT_INPUT.json` file without overwriting an existing file, retain the unchanged `ORIGINAL.zip`, and invoke `verify_saved.py` with that folder and a new output path. The reader refuses to overwrite its result.

## Cost and remaining boundary

The original wrapper recorded 833.621052188 seconds, per-command wall time, and waited child CPU. These measurements exclude checkout and external setup, and are not a total CPU/GPU, teacher, remote-provider, or end-to-end training cost claim.

Generation-domain repairs belong to a later separate source epoch. This evidence changes no production code, test assertion, timeout, retry count, package selection, or parent selection. Its only blob-policy change is the exact path of this unchanged original ZIP; the standard 512,000-byte limit and checker remain unchanged.
