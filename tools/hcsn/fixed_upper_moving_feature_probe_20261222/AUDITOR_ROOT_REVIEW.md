# Root review of the saved-artifact auditor

The root read audit_results.py, audit_support.py, AUDIT_CONTRACT.json and the saved 27-check algebraic self-check before any moving-feature real trajectory or fitting.

The auditor independently reconstructs the fixed initialization, nine-step boundary recurrence using old-state messages, final/history feature slicing, fit-only normalization, all readout metrics, Newton gradients and Kronecker Hessians, Armijo tests, retained endpoints, nested-objective relation, baseline identities and recorded timing. It uses only retained x/v and analytic-field observations: it does not independently replay their ODE trajectories. That conditional scope is explicit.

Both the source-evaluated and independently rounded normal residual must separately satisfy the original strict 1e-10 gate. A second equality test between the two rounded residual scalars is not imposed. This decision follows the already retained seed47 head-refit precision incident and was fixed while all new moving-feature outcomes were unknown. The scientific solver and its acceptance gate are unchanged.

The nested-objective allowance follows 1-strong convexity of sum CE plus one half squared head norm: F(w)-F* <= ||grad F(w)||^2/2. Embedding the final-six head in the final six history columns preserves logits and penalty. This provides an endpoint fit comparison, not a development-performance ordering.

Root's source review found no scientific fit, x/v integration, VJP or linear solve in the auditor. The synthetic self-check records 27 checks, zero real-data/result reads and zero such scientific operations. Root did not rerun it. The contract and auditor source hashes must be checked before and after result validation. Every failure or missing seed remains visible.
