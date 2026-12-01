# Homogeneous roundoff certificate — source DRAFT

This independent research crate contains:
- a checked exact signed-dyadic certificate arithmetic module;
- separately observed binary32/binary64 mul/add/sub/ReLU calls;
- a read-only ordered adapter from the prior homogeneous exact IR;
- pointwise error propagation and complete same-DAG Q* binding;
- strict action status and a nonnegative finite-DAG loss upper bound;
- exactly three proposed new public controls.

Current status: **NOT COMPILED, NOT EXECUTED**. No private inputs or external authority.

The new Git DRAFT is authoritative for review. During authoring, the primary environment became unavailable and a final local source/document patch failed before its file read could complete. The author recovered source text in V8, preserving the intended algorithm and controls while normalizing some comments/layout. Exact byte equality with the unavailable disk is not asserted. Nothing was numerically executed during recovery.

The dependency path resolves in the repository's qualification directory. It reuses the fixed exact crate's types and IR, not its previous control executions. See THEORY.md, SOURCE_BINDINGS.json and CONTROL_PLAN.DRAFT.json. No workflow is added or triggered by this source publication; a future execution envelope needs separate review and freeze.
