# Credit-regression execution scope — pre-measure parent steering

The original update protocol is retained byte-for-byte. Before the first
update execution, the root agent directed that the already independently
reviewed credit qualification not be repeated. Its official Colab v2 result
has 57 verified files, all 18 original byte records identical to ROG, and
all 480 finite-difference comparisons passing.

Accordingly this stage reuses that frozen credit evidence instead of rerunning
the standalone 21-record/480-comparison suite named in the original plan.
This is an explicit execution-scope change before observing update results,
not a claim that the duplicate suite ran on the new integrated ELF.

The new ELF still receives direct integration checks: its complete baseline
forward, all 8320 gradients, 16640 eligibilities and loss are independently
compared to the unbounded-integer evaluator at every distinct before/held-out
parameter point. Accepted update output is checked against independent full
integer recomputation, and its full continuous F64 objective is checked
separately. The source identity of all frozen credit/forward modules is
verified against the build receipt. No numerical threshold is relaxed.
