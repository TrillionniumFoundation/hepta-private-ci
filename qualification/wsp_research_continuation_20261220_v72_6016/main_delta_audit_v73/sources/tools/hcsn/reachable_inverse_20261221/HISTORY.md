# v3 protocol history

v2 was executed once from its frozen archive. All four candidate scales were rejected on fit-trajectory reachability before regression, leaving the raw model unchanged. The v2 results archive is SHA256 `fb59a7aa13244c79c9b1281063090a52ff76f00eeae32cf9681a122eaca5d113`. See `../inverse_force_20261221/RESULT_REPORT.md`.

v3 is an explicitly adaptive continuation based on that fit evidence. Before any v3 execution, it adds one analytically computed, per-example scalar beta shared by all eight feature coordinates and all four original scales. It retains every other algorithmic hyperparameter, the original raw coefficient anchor and fit-only candidate acceptance. No v2 source, result or protocol is overwritten. The unchanged already executed 32-raw VJP-SGD baseline is referenced, not rerun.

The new worker must reject non-strict original q0; it does not repair sigmoid saturation, clip targets, impose a positive beta floor or silently retry adjusted targets. The target uses the analytic output CE derivative but no body BP/JVP. Additional reachability and diagnostic costs count toward v3 total cost.

Status at this protocol entry: implementation and static review only; no v3 forward, regression or training executed. The executor will bind all source, binary, input and output identities in a separate receipt.

## First compilation attempt and explicit scalar type repair

The first real v3 compilation stopped in `build_reachability` with Rust E0599: the local `load_deltas` array initialized as `[0.0; 8]` left the parsed floating type unresolved when checking `is_finite` and `abs`. The owner and all model operations were never started. The complete failed attempt remains in `/workspace/scratch/da8d4b2df479/audit/reachable_inverse_v3/RESULTS.zip`, SHA256 `885bb26b04e605a7fe475dab945a52a7c08040e719dc6881bcde611c3483ec69`.

Before any scientific execution, the sole Rust repair changes that initializer to `[0.0_f64; 8]`, making the intended existing f64 array and `parse` result type explicit. The protocol, numerical formulas, candidate settings and selection rules are unchanged. The failed attempt is retained; root will freeze the repaired source and compile in a new independent `run2` directory. Static review and formatting of this repair do not establish that compilation or any scientific check has passed.
