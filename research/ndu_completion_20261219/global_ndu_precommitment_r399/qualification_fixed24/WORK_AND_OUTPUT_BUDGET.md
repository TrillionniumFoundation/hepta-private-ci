# Fixed24 source and output budget — SOURCE_ONLY

Four runtime modules suffice: the unchanged joint_moment_state.py and global_ndu_embedding.py, plus independent embedding_reference.py and qualify_global_embedding.py. Runtime sources are below1MiB. The new reference and qualifier do not import full54/full133 qualification entries or any model/provider library.

Complete numerical counts:
-24 candidate calls,12 returned,12 exact refusals.
-16 embedding calls and8 outer-grid calls.
-15 independent references and12 atomic probability/payoff rows.
-274 checked candidate Fraction operations.
-Maximum candidate reported fraction bits259 (intended N12 refusal).
-Zero square-root/isqrt/transcendental/H/model/provider/old-menu calls.
-The largest grid has17 coordinates on each axis and289 declared pairs, but only its32 adjacent differences are inspected. No289 inner-policy loop is run.

Normal scalar inputs and reference outputs are small exact fractions. Intended refusal inputs have up to255-bit denominators; the failed257/259-bit arithmetic results are retained through their operation operands and bit diagnostics, not as successful values. Every source's original256-result-bit and8192-operation gate is unchanged.

A conservative fixed-tree serialization allowance is20000 charged scalar/container slots at128 bytes each, plus256KiB for wide exact values and bounded error/scope text. This bounds the complete fixed qualification tree by2822144 bytes. Allow512KiB for the established owner envelope, yielding3346432 bytes, below4MiB and below the existing8MiB RESULT cap. The allowance includes duplicated plain representations of prepared results and the small proof-reference values; no entire report string is embedded a second time.

The bound covers the declared fixed paths and complete retained intended refusals, not a promise of successful persistence after arbitrary runtime failure. The physical owner must keep complete original streams, finite caps and primary/secondary errors. Serialized size is not Python RSS and the checked-operation count is not total CPU time.

The earlier single-CPU/nice15, CPU10/15,AS256MiB,RESULT8MiB,wall30/parent45+cleanup5 and256MiB free-space floor can be retained in a separately reviewed owner adaptation. No resource limit is raised here and no owner is invoked. A fresh native interpreter/root/request identity must be bound before an actual.

No actual runtime/memory/output measurement is claimed. All counts and hand results in this package remain static predeclarations until root authorizes exactly one bounded qualification.
