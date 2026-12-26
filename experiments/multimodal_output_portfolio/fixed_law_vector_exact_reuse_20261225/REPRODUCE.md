# Replaying the independent exact-reuse profile

This directory is source-only until the complete manifest has been published. It is a new execution profile; it does not replace the original finite reference or its fourteen-case qualification.

Materialize this complete directory and the unmodified sibling `fixed_law_vector_reference_20261225` from immutable Git objects. The sibling must match manifest `5421ac5fd780467003adc8819ec1d907538a4aff31e810c290a32e907d3eb380` at commit `a83672d2114c7599eccb380174acea756edcc9cc`, including all nineteen members. Never substitute the current branch tip for the pinned reference.

A plan JSON contains exactly the required source locations and published identities:

```json
{
  "source": "/absolute/materialization/fixed_law_vector_exact_reuse_20261225",
  "reference_source": "/absolute/materialization/fixed_law_vector_reference_20261225",
  "source_manifest_sha256": "<actual published new manifest SHA256>",
  "source_commit": "<actual complete-source Git commit>",
  "runtime_profile": "local_cpu_reference_v1",
  "output": "/absolute/create-only/first-execution"
}
```

After explicit root publication/authorization, launch the exact admitted executable under an independently retained outer process with a 120-second limit:

```sh
PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 /opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3 /absolute/materialization/fixed_law_vector_exact_reuse_20261225/run_reuse_once.py /absolute/PLAN.json
```

The runner validates and snapshots both complete source closures, then starts one 90-second child. The child verifies new source before importing scientific modules, admits the exact executable/CPython version, binds the original module origins, and performs only the frozen new qualification. No installation, cloud allocation, original fourteen-case rerun, external data fetch, private input or training is part of this command.

`reuse_source_comparison.py` is a stdlib read-only AST check. It can be used before scientific execution; it verifies only the explicitly normalized nested enumeration bodies and unchanged failure handler. A passed AST check is not a passed numerical qualification.

Retain `ORIGINAL_PLAN.json`, both snapshots, every science file/journal, stdout/stderr, `OUTER_RECEIPT.json`, `OUTER_FILE_MANIFEST.json`, the complete first ZIP and its archive receipt on success or failure. Preserve the outer process receipt as well. Do not overwrite an output directory or automatically retry after any failure. Publish small public receipts and save the complete original archive in Library after verifying member identities.
