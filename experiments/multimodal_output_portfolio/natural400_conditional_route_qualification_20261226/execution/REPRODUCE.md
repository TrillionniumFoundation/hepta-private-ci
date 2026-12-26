# Conditional-route fixed pure14 first qualification

Source-only until root publishes the complete source and actual publication receipt.
Use the existing normal rog h_process_start with stable key ndu-conditional-route-pure14-first-29c21622-20261226-v1.
No shell, no new model, no bank/result/eval path. Do not rerun LP18.

CLI:
 /usr/bin/python3.14 -I -S -B <root>/execution/supervise.py
 --commit <actual full new commit>
 --executor-manifest <exact EXECUTOR_MANIFEST.json SHA256>
 --publication <actual root-authored publication receipt>
 --output <root>/first_qualification_q1

Normal request: timeout60s, CPUQuota100%, MemoryMax536870912, nice15.
OMP_NUM_THREADS, OPENBLAS_NUM_THREADS, MKL_NUM_THREADS, NUMEXPR_NUM_THREADS and PYTHONDONTWRITEBYTECODE are all1.
Child work15s / CPU10,12 / AS256MiB; child wait20s; outer deadline30s / CPU20,25 / AS512MiB.
Records4MiB/128, planned117 actual events; child ZIP8MiB and outer ZIP16MiB checked after archive.
Actual limits/readback, full original request/return/refusal, complete archive and authoritative exit0 all required.
If first outcome is unknown, recover only the same original key/job. No automatic retry.
The fourteenth-group result and independent original readback are new qualification, not a deployment or natural-data result.
