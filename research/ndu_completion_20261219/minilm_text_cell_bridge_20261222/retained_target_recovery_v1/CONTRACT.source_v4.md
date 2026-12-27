# Retained Cargo target admission and source_v4 successor

## Scope and historical status

This is a source-only recovery package. Root alone publishes normal refs and executes the requests. The original `build_run_v1` stopped before any Owner; `build_run_v2` started one Cargo Owner and ended H1 with the original `actual_expected_exit` / `absolute_deadline` evidence. Its seven files and warnings remain in place. The eight pure tests, four ORT forwards and original Cell case remain unexecuted at this package's preparation.

Root accepted the independent old/new meter comparison at normal ref `3ecb68336bdd02c5c49c986566d97b04a5305b23`: 68,773 files, 12,434 directories and 5,195,823,152 named bytes; metadata SHA `14752f35e1d1c542346e898e467aa1356fe70285ec168fc36321a138d48cb468` matched. Reported scan times were 28.044307708 s and 3.213876889 s. This package reuses that exact new meter. It does not repeat the comparison or infer warm-content validity from timing.

## Fixed paths and order

The common absolute root stays `/home/qian-qi/.cache/ndu-mm384-split-282018-v2`. The retained TARGET stays `build_run_v2/target`; the entire `cargo_home` is the other captured root. Neither is copied, moved, cleaned or written by the producer/materializer.

1. Root binds the original closed H1, six MF member pins and MF pin in WARM_CAPTURE_INPUT. The producer checks actual original argv/cwd/empty stdin, both full streams and the independently persisted Owner receipt. It does not treat the failed Cargo as a completed build.
2. One new preparation H creates only `warm_target_admission_v1`. It fully hashes both roots twice, with exact names, nine-field metadata and common first/last strict metadata walks. The second pass checks each file against the first as it is read. All original 2,268 cache content pins and ten exact pack-pair rules are joined.
3. Root accepts the new H0, full gzip/RESULT/MF and decoded manifest identity. Unknown actual fields in the templates remain null until then.
4. The create-only materializer writes `source_v4`, `NUMERIC_BINDING.source_v4.actual.json`, and `source_v4_materialization_v1/MATERIALIZATION_RECEIPT.json` on both hosts. All 15 Python sources are compiled for syntax before the first write; no source module is executed here. Old source/binding/profile/failed-run directories and runtime locks remain in place.
5. Root fills `AUTH_build_v3.json`. The new stage output is `build_run_v3`. Before Cargo, the same warm reader performs a third full per-file SHA read of both roots against the accepted manifest. This runs within the original build work/H clock, using its own 16 GiB reader, not the original 8 GiB reader.
6. The original Cargo argv, Owner, default features, lock, offline flag, profile, target triple, one job, sample cadence and limits remain unchanged. This is the third stage attempt and second actual Cargo attempt. The result must derive successful commands from the actual receipts; these ordinals are history labels, not success.
7. ROG retains the original two Owner commands and 4+1 science. Only the shared source/freeze/binding identities change. No target or Cargo cache is transferred to ROG. Existing received-ELF and integration directory contracts remain in force.

The retained target is authorized mutable input during the new Cargo. Its pre-run full manifest is provenance, not a byte backup or proof that every incomplete Cargo object is semantically valid. Original Cargo fingerprinting and the new real qualification must decide whether the retained work can be reused. There is no automatic deletion/retry/cold fallback.

## Content and link gates

The source_v3 freeze plus all 24 old source files and the controller Python are fully pinned before/after preparation. The seven original failed outputs are fully pinned before/after and again around the new build. The old H remains exit 1.

Each captured regular file is opened with O_NOFOLLOW via its held parent fd, checked before/open/EOF/after, and fully hashed. Every name is charged, including both names of a hard link. Across TARGET and expanded CACHE, each regular-file inode group must have one identical full pin/metadata tuple and exactly as many observed names as its nlink. Repeated directory inodes reject; they are never deduplicated to reduce accounting. Parent-fd/name joins and root-parent joins prevent a detached fd from silently becoming the named-root evidence at the checkpoints.

The only symlink handling is the existing literal source/license rules. No generic symlink or generic multi-link file exception is added. The four root Cargo override/credential names are rejected before their contents can be read. Source metadata and all generated cache names are retained; the ten original pack pairs are explicitly rejoined. Their observed 1-to-2 nlink/ctime change is permitted by the already existing `cache_snapshot(..., initial=False)` branch. The cold `initial=True` implementation is byte-identical and is not weakened.

Full-content reads plus first/last metadata observations are sampled observations, not an atomic filesystem snapshot, global writer lock or storage reservation. Root must not authorize a competing writer to these owned roots during capture/admission. Unobserved mutations cannot be ruled out by claiming only a metadata sample.

## Separate budgets

Let q be the admitted sum of every file/link name in TARGET and CACHE. The producer reads 2q named content bytes and the build gate reads q again. The explicit total is 3q, plus fixed/source/old-failure/license/output reads. Both hardlink names are included.

The producer has an independent 28 GiB requested/returned read cap, 128 MiB write cap, H1200/work1100/final1180, 1 GiB process memory and CPU100%. Its cap covers two complete passes under the original q ≤12 GiB logical ceiling plus bounded control/retention reads. The pre-Cargo independent reader has a 16 GiB cap and zero writes; its time is part of the unchanged H1800/work1680/final1760 build. Its post-Cargo reads check immutable controls and old outputs, not equality of the intentionally changed target.

The original byte_inputs Reader remains 8 GiB and is not used for warm target/cache content. The original Owner is unchanged. The 12 GiB root, 12 GiB free, 8 GiB build memory, 20 GiB two-host aggregate, one-second free checks and ten-second completed-sample cadence remain. The new meter reduces path-resolution work without changing those original limits.

Preparation counters distinguish full file bytes, requested bytes, EOF probes, readlink bytes, directory-fd/scandir operations and metadata hashes. These counters are not physical block I/O measurements. BUDGET.json gives all finite caps and distinguishes the historical comparison's whole-root upper bound from the future actual q.

## Retention and failures

Normal preparation outputs are TARGET_MANIFEST.json.gz, RESULT.json and MANIFEST.json. The gzip is one mtime=0/level6 member, bounded to 65 MiB compressed and 64 MiB decoded. Every original content pin, exact pathname and metadata tuple is in the decoded manifest. The decoded structural entries have a 48 MiB incremental bound and hardlink groups an additional 8 MiB bound before final encoding. The build verifies full compressed and decoded identities, gzip end/CRC and no concatenated member/trailing data.

Writes are new O_EXCL/NOFOLLOW independent 0600 files, with full write, fsync, full readback and directory fsync. Original target/cache/sources/output files are never written. All partial file/iteration/close failures remain in the result or bounded FAILURE prefix. A failed second pass identifies the matching first-pass prefix and any first mismatch; it does not call that pass complete. Late close/fsync/readback failure makes the H nonzero even if an earlier RESULT had already been written.

No producer, materializer or warm gate calls Owner, rustc, Cargo, ORT, a model or a test. The producer's two explicit Python compiles and two pure-definition module executions are separately reported. The materializer performs 15 compile-only operations and zero source-module execs. Actual preparation/build/integration fields are pending.

## Input/acceptance interfaces

WARM_CAPTURE_REQUEST contains the complete fixed source and exact payloads; Root fills the original closed-H1 evidence and the actual source publication. AUTH_build_v3 adds exactly one typed `accepted_warm` object to the original build fields. It binds the new H0, producer source pin/publications, fixed output paths, compressed/decoded/RESULT/MF pins, and the original closed H1. Null, missing or wrongly typed pins reject before Cargo.

The source_v4 main still calls the original cache checker, original 97-object compiler snapshot, 15 Owner roles, 10,505 workspace sources and original immutable boundary checks. The only scientific-path source changes are source/output/binding paths, the exact meter replacement, the explicit warm gate/callback and the source count 24→25 for the new warm module. The four numeric v6 sources and their complete pins are unchanged.

The original integration AUTH common fields plus accepted_build, accepted_observation, numeric_binding and scopes are unchanged in meaning. It must bind the source_v4 freeze and relocated binding. The original Cell fixture remains explicitly `trained_head=false`, `semantic_decoder=false`; this recovery does not turn it into a trained-head qualification.

## Validation status

Author validation here is source-only: exact parent/new reconstruction, lexical delimiter checks and interface/budget arithmetic. No Python parse, full scan, compile, test or candidate was executed by this agent. Root's accepted meter comparison is a prior actual, not a warm-admission result. The independent warm capture, third content pass, resumed Cargo, eight pure tests and ROG 4+1 remain pending.
