# Fixed five-parent generation driver

This stage completes the actual-profile entry point for the core in #7389.
It does not change the already sealed rank-one protocol in #7387.
No real checkpoint has run when this driver is published.

The source tree needs this directory and the sibling
wsp_renewal_exact_certificate_20261129. Original pinned source needs
study_io.py and vendor/{data_contract,value_graph,own_context,public_sampling}.py
from def96748960a30eaf917bd43a368cfddddfd547f.
The full original protocol has SHA256
adca7eed0c7dc63a5d884fc44f8e8431d7dae56eb44d0566d522eb8dae405d10.

Only the previously authenticated 170 private inputs are used:
five models, five hidden caches, and 160 original GEN graphs.
Keep these and all emitted models/action arrays outside public Git and CI.

    OPENBLAS_NUM_THREADS=1 python -B run_safe_q.py \
      --inputs /private/original_inputs \
      --pinned /private/pinned_original_source \
      --original-protocol /private/original_protocol.json \
      --output /private/new_safe_q_attempt

Use Python 3.11 with NumPy 2.3.5. Each parent has a 120-CPU-second
cooperative cap. Reserve at least 1 GiB, preferably 2 GiB, because the
maximum dense constraint matrix plus construction copies can exceed
470 MB before adding graphs and exact arithmetic. Calls in progress
are not forcibly interrupted; the host controls any hard process limit.

Each admitted local/control and QP head is saved as a full model, reread,
and re-forwarded before its actions enter the independent exact checker.
Bound action arrays, model SHA, graph SHA, original action SHA, exact
certificate and original F64 DP difference remain linked in the output.
Both model variants are sealed before their generation evaluation.
No held/fresh worlds are opened.

A mathematical path certificate and practical generation gate are separate.
The latter retains the original mean improvement above 1e-8 and worst loss
below 0.05; the stronger path-safe status also requires actual F64 positive
target gain and no material F64 loss. There is no production adoption.

Every failed parent retains elapsed cost, partial work and source-forward
counters. It is not retried; the process exits nonzero after saving all
parent statuses. Existing output directories are never reused.
