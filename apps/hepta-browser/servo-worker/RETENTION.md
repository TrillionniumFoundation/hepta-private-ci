# Worker operation identity retention

One live Servo worker now admits at most **1,024 distinct operation identities** over its lifetime. This is an explicit new worker limit. The existing host limit of 1,024 nonterminal operations, host cache of 256 terminal results, and 64 MiB journal byte limit have different scopes and are unchanged.

Dispatch first checks whether the ID already exists and whether its canonical payload digest matches. It returns the retained observation before applying the new-ID limit. Reusing an ID with different payload bytes remains an error. The worker never evicts a pending callback or a terminal result to make room; completing an operation does not free its identity. Observe and reconcile continue to use the same retained entries when new-ID admission is closed.

New reservation enforces the same bounded stable ID syntax already required by the host, before allocating the owned ID. It preserves the existing order of typed-action shape checks, reservation, and WebView execution. Action validation or evaluation errors after reservation retain their original ID as before.

A capacity error is an ordinary framed worker error. It is not an authenticated host-side proof that no effect entered, and it does not authorize retry, automatic worker restart, or profile replacement. The existing host retains uncertain dispatches in its journal. Cleanup still requires the exact child owner's exit and matching close; stopping a worker does not invent outcomes for its unresolved operations.

The registry regressions exercise the actual production registry, retained callback and receipt helpers, including a late observed result after saturation. They require the normal pinned Servo worker Rust build and tests. JavaScript consumer tests do not execute these Rust cases or establish native Servo qualification.
