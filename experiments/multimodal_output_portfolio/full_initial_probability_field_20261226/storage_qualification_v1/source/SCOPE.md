# Dense storage-only candidate: scope and failure contract

This is an unexecuted source candidate against the failed v2 published at ba50691881dc12785c7ab76cb916ca414fd5f864. It does not change the 9 dynamic + 1 static, 2 VJP, 4 FD numerical matrix, input words, tolerances, budgets, or tariff refusal. The original v2 remains FAILED.

## Content reuse

Existing storage already writes each typed content digest once. The new cache saves repeated np.save work only for exact metadata-free C-contiguous little-endian F64 arrays. Every independent array snapshot still reads all current C-order bytes and hashes them. Within one captured graph, repeated aliases of the same object use the existing seen/object_ref mechanism and do not reread the array. The key includes dtype, complete shape, and raw-word SHA256; no object id, writeable flag, or owner identity substitutes for this check. On a miss np.save receives an array over the immutable bytes just hashed. On a hit it references the previously retained exact npy content key and length. Shape/dtype differences and mutable-array changes do not hit the same entry. Other arrays use the original np.save path.

Entries made in a frame remain local until finish has returned after fsync and full frame readback. A failed or unacknowledged frame never publishes cache entries. The same SHA collision assumption as the existing content-addressed format is retained. Typed graph, numpy bytes, reader format, and global content keys are unchanged.

## Request/attempt/return boundaries

A non-tick call first increments requested and saves its complete args/kwargs, identity, parent, case, phase, intent and counter snapshot in one existing request capture. Only after that capture has returned does attempted increment and the function start. This replaces a separate call_intent event; it does not remove durable before-call evidence. q_step retains its independent durable intent and current-word hashes exactly as before.

A request retention error means the observer can state that this process did not invoke the function (attempted remains 0), but a recovered pre-attempt snapshot alone never proves that a subsequently lost process did not enter the function. Recovery must use actual terminal counters or completed-return/failure records. Where the process's later state is unavailable, the attempted/completed range is UNKNOWN, not zero.

Once the function returns, returned increments before capture. If that capture fails, returned=1 is distinct from retained acknowledgement=0; the completed-id index is not updated. A computed result is not relabelled a compute failure or a complete accepted return. An actual function exception increments failed and retains its failure event, as in v2. Resource refusal before entry increments refused_before_call. No automatic replay is introduced.

## Timing

New measurements separately accumulate write_all, header fsync, frame fsync, frame readback/hash, commit metadata construction, fresh F64 word read/hash, and np.save attempted/returned/failed counts with wall and CPU time. Failure paths add elapsed time in finally. Existing capture precommit timings remain. Nested totals must not be added as disjoint phases. A new STORAGE_TIMING.original.json is written during finalization, also on failure. It does not claim CPU-quota or filesystem-device causality.

## Counts and unproven runtime

Expected mathematical calls stay 3868 returned plus 4 intentional tariff failures. There are 3872 intended requests, of which 2880 are ticks. Therefore 992 separate non-tick intent events are replaced by existing request captures: expected captures remain 4907, events become 2911 rather than 3903, frames become 7818 rather than 8810. A single final timing JSON is extra metadata outside the frame count. All raw/frame/resource caps remain unchanged. Header fsync and external metadata fsync are not included in frame_count.

Original timings were nonstationary: base tree 329.639 s, subsequent complete trees 52.322 / 51.838 / 52.099 s. Capture precommit total was 41.446 s; it does not explain the full 605.278 s. Neither the cache nor 992 fewer synchronizations gives a proven 600 s runtime guarantee. No new Dense execution is authorized by this candidate.

## Required new pure qualification

Eight fixed literal cases cover repeated values in new objects, changed values in the same object, shape/dtype separation, fsync-failure cache publication, atomic request+intent, unchanged tick intent, no attempt after request fsync failure, and returned-but-unacknowledged after return fsync failure. Their source is supplied but has not been run. Each case saves the actual report before its assertion and retains its own full frame prefix. No old storage/model qualification is replayed. A future executor must bind the unchanged reader/fraction modules, actual NumPy environment, this source identity, and bounded resource/outer preservation before running these cases.

The eight pure cases have a separate bounded execution profile and are never a substitute for the Dense 9+1 mathematical qualification. The npy_cache_hit entry is count-only; its fixed zero wall/CPU fields do not measure hit overhead.
