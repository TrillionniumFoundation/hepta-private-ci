# Context lifetime clarification

The frozen protocol limits native execution to 128 cases, one semantic candidate, 120 seconds of native wall and 64 MiB. It did not require a 120-second deadline for discovery and interactive receipt collection.

The first immutable context used both max_native_wall_ms=120000 and max_total_wall_ms=120000. While the exact public verify request schema was recovered, that context's calendar lifetime expired. Original verification operation x230 / 1a273757822-10ced-17281, request SHA 5cf88409d25492b11c1f7c375d34a26ae928ea5656d98d60633b5e31025caa01, ended in E_HIA_BUDGET: context total wall budget has expired. This real rejection did not perform a native check.

A fresh immutable context retains the exact source, workload, objective, cost policy, compiler/target profiles, 64 MiB memory cap and 120-second native cap. Only max_total_wall_ms becomes 600000 so the admitted tool sequence has ten minutes of calendar lifetime. It contains the same single semantic candidate. The old context and failed requests remain preserved; no profile, permission, runtime configuration or existing object is edited. This follows the original terminal rejection's correct_input action; it is not replacement of an unknown operation.

Two earlier malformed verify subject requests were rejected at the public input-contract layer without an operation identity. Both are retained. The actual versioned runtime tool catalog was then read and its Git blob SHA checked; subsequent verification uses its precise documented subject forms.

