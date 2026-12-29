# Runtime source closure and preserved upstream files

The first static package preparation (plan-v1) stopped before any model or
control execution because its collector followed every import in every
archived Python file, including the original uncalled Torch comparison.
That original failure and its script/log remain preserved.

The 57 original files remain bound byte for byte. They include upstream
model/config files retained by the old native qualification, even though
the new query owner does not import them. The source archive is therefore
a strict superset of the actual runtime import closure.

The revised static collector starts at run_query_epochs.py and
verify_query_epochs.py. It follows every project import, including function-
local imports, except two explicitly recorded statements in the unchanged
native_renewal.compare_upstream function (line 549). That function is an old
Torch/native comparison entry, called by the old qualification path; it is
not called by this protocol. Its source hash and complete import statements
are bound in SOURCES.json. The actual query path uses prepare, quantize and
exact_integer_step, not compare_upstream or native_renewal.qualify.

No third-party dependency is silently accepted. Unexpected external imports
in the active closure remain an error. At actual loaded-source checks, any
torch module or direct-stem upstream package import is explicitly rejected.
The original upstream files remain in the package for provenance, without
a claim that their inactive external dependency has been executed or
qualified by this work.

This amendment changes source collection and runtime import observations
only. It does not alter the 57 original sources, nine cases, functions,
operator inputs, thresholds or computation budgets. The first failed
preparation was AST/data processing with zero Rust, Memory, Cell or HIA calls.
