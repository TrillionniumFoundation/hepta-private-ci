# source_v6: exact retained-failure admission repair

## Reason and evidence

The source_v5 warm capture stopped at `exact_unfinished_original_Cargo_stage` before target scans, writes or Owner execution. Root identified the original attempt as desktop/`1a2b76a0c02-d253-3d853`, digest `a2e06a5c01ad8a13bda357d9f8f89bc624528ac87086a9fdb34cfee3497aab06`. Its failure and the source_v5 originals remain retained.

The gate had carried two assumptions from a different failure shape: outer `actual_expected_exit`, and an attached `command.receipt_pin`. The accepted build_run_v3 RESULT instead records `owned_command_failed:cargo_worker_host_lib`; its command has four explicit null attachment fields. The separate Owner receipt exists, is fully retained and closes with return code -9 / `absolute_deadline`. Root's complete original acceptance is normal commit `ec622f4fbdb4b77c2445c76fa95d2153f788e562`. The repository peer independently checked the exact shape against the recovered originals. This source package uses those supplied observations and does not claim another host read.

## Exact repair

The gate requires the original schema, stage=build, passed=false, artifact=null, tests=[], cleanup_errors=[], original source_v4 freeze and exactly one command. The outer error is exactly RuntimeError/`owned_command_failed:cargo_worker_host_lib`.

The command has exactly ten keys: argv, complete, expected_exit, name, owner_exception, receipt, receipt_pin, stderr_pin, stdout_pin, validation_error. It must be the named Cargo command, complete=false, integer expected_exit=0; owner_exception equals the outer error; validation_error is exactly RuntimeError/`absolute_deadline`. receipt, receipt_pin, stderr_pin and stdout_pin must all be null. The known non-null, previously admitted warm_admission object is left intact; it is not treated as the new capture.

The independent receipt still comes from the original MANIFEST. The full MANIFEST, six members, nine-field member metadata, separately selected RESULT and receipt pins, exact Cargo argv/cwd/empty stdin, return code -9, passed=false, deadline error, cleanup_error=null, two EOF flags, started/wait/ECHILD/group-absence flags and both complete stream lengths/hashes are checked exactly as before. No closure check was removed. No fallback accepts a different outer failure shape.

The new Python source delta is five files / seven hunks / +22/-13. Four modules only relocate the local source or binding namespace; warm_inventory changes its output directory and this predicate. The other twenty of twenty-five sources are byte-identical to source_v5, including Owner, compiler and disk logic. SOURCE_FREEZE retains all four original numeric-source pins.

## Fixed paths

Root remains `/home/qian-qi/.cache/ndu-mm384-split-282018-v2`.

| Role | Relative path |
|---|---|
| Materialization parent | source_v5 and NUMERIC_BINDING.source_v5.actual.json |
| New source / binding | source_v6 and NUMERIC_BINDING.source_v6.actual.json |
| New materialization receipt | source_v6_materialization_v1/MATERIALIZATION_RECEIPT.json |
| Historical source observed by warm capture | source_v4 |
| Historical failed Cargo output | build_run_v3 |
| Retained Cargo target | build_run_v2/target |
| Cache | cargo_home |
| Preserved failed warm output | warm_target_admission_v2 |
| New warm output | warm_target_admission_v3 |
| Still-unstarted build AUTH / output | AUTH_build_v4.json / build_run_v4 |
| Still-unstarted integration | AUTH_integration_v1.json / integration_run_v1 |

PRIOR and TARGET remain independent. Neither materialization nor capture copies, deletes, cleans or mutates target/cache. Only future admitted Cargo may update its retained build products. All old source, binding and failure entries remain in place.

## Authority and request joins

The new capture template already contains the genuinely accepted historical build_run_v3 H1 and its three original selected pins. Root fills only `approved` and the new reviewed source publication before that capture. This historical H1 is not promoted to warm H0.

The new build AUTH retains the same thirteen-field interface. Its accepted_warm original_closed_build equals the historical capture input byte-for-byte as a JSON value. New warm H0, publication, RESULT/MANIFEST/gzip/decoded pins remain null and must come from the new successful capture. materialization_complete remains false until the required source_v6/binding copies are actually accepted. Build stage four and Cargo attempt three have not been run by this package; the original build request key is retained because Root has not started it.

The materializer CONFIGs are explicitly nondispatchable until Root fills approved and actual source_publication, then recomputes the exact UTF8 stdin SHA in argv. The capture request has a fresh v3 key. Materialization uses fresh v6 keys on desktop and rog. All actual success slots remain null.

## Create-only materialization and data identity

The parent is the already installed source_v5 package from normal commit `59bd5a6fef13a2aeb633a9083c68f88cb6fce6eb`, immutable bundle `882bbf7c918e24cdae64e3b0b3dbd1c5fab7a9fc` (3,131,655 bytes / SHA256 `77b2b8e745e1867ef66d13f72e2d6c413e015eadd1198ed7e08d5160a08ecd9a`).

The materializer reads all twenty-seven parent files twice: twenty-five sources, freeze and binding, totaling 2,264,967 bytes. Five unique ASCII replacements reconstruct the four namespace-only changes; the complete new warm_inventory module is supplied through the already existing pinned CONFIG field. It verifies the whole new source pins, reconstructs SOURCE_FREEZE, and changes exactly one local source-root string in the raw binding. Original metadata JSON and eighteen-digit nanoseconds are not reserialized.

All fifteen Python files are syntax-compiled and code objects discarded before the first write; no candidate is imported or executed. The twenty-seven new payloads total 2,265,715 bytes. Each is created with O_EXCL/O_NOFOLLOW, mode0600; new directories are mode0700. Two whole content/pin/metadata readbacks, old input reads, exact source inventories and root-entry preservation remain. The final independent receipt is fsynced and read twice; terminal stdout and H exit must also pass because that receipt precedes its own last close. Any partial files or late errors remain preserved.

## Unchanged finite bounds and science

The materializer retains H120/work90/final110, 256MiB memory, 128KiB stdin, 16MiB read, 4MiB write, 128KiB receipt, and the original FD/call limits. Two old plus two new full reads total 9,061,364 content bytes before bounded stdin, receipt and EOF charges. New payloads plus maximal receipt fit the original write cap.

Warm capture retains H1200/work1100/final1180, 1GiB memory, independent 28GiB read and 128MiB write ceilings, two full target/cache content passes, full metadata and alias checks. Pre-Cargo still performs the third full pass using its separate 16GiB read ceiling inside build WORK, with no writes. These observations are not atomic snapshots or reservations.

Build remains Cargo3600/work4700/final4780/H4820, eleven Owner ceilings totaling3780, sample cap472 and free-probe cap4724, with the same 10-second completed-sample and 1-second free-probe cadence. The exact Cargo argv, --locked/--offline/default features/profile/triple/-j1, CARGO_INCREMENTAL=0, original Owner and tools remain unchanged. Integration remains work540/final580/H600 and caps200/2400. The 12GiB free/root floors, 20GiB aggregate, 8GiB build memory and CPU/nice settings are unchanged.

The original eight pure Rust tests, four actual ORT forwards and one ignored Cell case remain the only scientific target. No K256 code, learned-head claim, new case or old build replay is introduced. The existing scalar Cell fence still has trained_head=false and semantic_decoder=false.

## Review limits

The author rebuilt and checked source text, exact forward/reverse deltas, all pins, materializer transformations and template joins in the V8 cache only. No Python/compiler, H, filesystem, model or normal-ref operation was performed for this successor. Root separately checks the actual original record predicates and owns materialization, capture and any later build dispatch. A successful static repair is not a successful warm capture or compiler run.
