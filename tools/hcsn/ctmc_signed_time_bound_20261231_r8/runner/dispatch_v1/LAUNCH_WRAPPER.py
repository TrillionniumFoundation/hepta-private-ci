import os, sys, json
if 0 not in os.sched_getaffinity(0):
    raise RuntimeError('ROG CPU0 is unavailable')
os.sched_setaffinity(0, {0})
if os.sched_getaffinity(0) != {0}:
    raise RuntimeError('CPU0 affinity readback failed')
command = ["/usr/bin/python3","/home/qian-qi/work/hcsn-audit-3c210f35677b/ctmc_signed_r8_source_v1/runner/run_isolated.py","--provider","rog","--input","/home/qian-qi/work/hcsn-audit-3c210f35677b/ctmc_uniform_r7r2_replica_v3/archive_v3/unpacked/science/RESULTS.json","--runner-manifest-sha256","5524e98202ed613ec728974c58c542fcba27837ecca43d6661b554400336d367","--runner-commit","769660241db8c4fc19fcfb671104bb91f375f299"]
print(json.dumps({'stage':'exec_frozen_wrapper','affinity':sorted(os.sched_getaffinity(0)), 'wrapper_argv':command, 'scientific_imports_before_exec':0}), flush=True)
os.execv(command[0], command)
