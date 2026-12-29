# Reproduction / authorization boundary

No candidate module has been imported or run during source preparation.
Root must publish both manifests, verify the immutable source bytes, and write
PUBLICATION.root.json outside the flat source/execution closures. The actual
commit and executor hash are runtime CLI bindings, not source placeholders.

Executable: /usr/bin/python3.14 -I -B execution/supervise.py
Required arguments: --source <PLAN.source> --source-manifest <SOURCE_SHA>
--executor-manifest <EXECUTOR_SHA> --commit <ACTUAL_PUBLISHED_COMMIT>
--publication /home/qian-qi/work/ndu-modal-allocation-synthetic-29c21622-20261226-v1/PUBLICATION.root.json
--output /home/qian-qi/work/ndu-modal-allocation-synthetic-29c21622-20261226-v1/first_qualification_q1

Normal h_process request: host rog, cwd /home/qian-qi/work/ndu-modal-allocation-synthetic-29c21622-20261226-v1/execution,
timeout_seconds=90, cpu_quota_percent=100, memory_max_bytes=1073741824, nice=15,
stable idempotency key ndu-synthetic-modal-allocation-v1-first-29c216-20261226.
OMP_NUM_THREADS, OPENBLAS_NUM_THREADS, MKL_NUM_THREADS, NUMEXPR_NUM_THREADS,
VECLIB_MAXIMUM_THREADS and BLIS_NUM_THREADS are all "1".

Only first_qualification_q1 may be created. A known/unknown durable job is
reconciled under the exact same key and arguments; never create a new key to
retry a failed or unknown science call. Any source correction is a separate
unexecuted revision and cannot change an old failure into success.

The source program requires no CLI natural-data path. Its only targets are the
two public manufactured fixture bundles constructed after ten actual
generations. The outer launches the checked snapshot, not a mutable live path.
Original source/intent/all raw frames/payloads/targets/results/failures/stdout/
stderr are retained. Archive and receipt are siblings of the output directory.
Successful child return is only one gate; actual normal-h terminal and archive
readback are also mandatory.
