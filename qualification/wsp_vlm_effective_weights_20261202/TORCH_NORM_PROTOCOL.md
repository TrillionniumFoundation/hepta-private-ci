# Pinned CPU Torch norm diagnostic

The 15 exact dyadic norms of completed result 3db61fa856770db62c78541bf77e44fc126f6c86344ffb4e8bc6252a6fee221e were independently checked by decoded F64 sums in result 05cd17503dba80711336b46263bd79ff95fc3b7f0fb8fd11e454785a09d41c3d; maximum relative norm-component disagreement was 2.220446049250313e-16. All effective BF16 hashes and modification counts match the released manifests. All fifteen six-decimal historical norm fields differ from the exact norms.

This separate read-only experiment diagnoses numerical reduction using an already installed CPU-only Torch 2.11.0+cpu and NumPy 2.1.3. The source initializer and libtorch_cpu.so are SHA-256 pinned. It does not install software, load a neural model, perform a neural forward, train, download another checkpoint, or change any source artifact.

For each of the same fifteen tensors, independently apply Torch's BF16 conversion and require the original effective hash. On fixed thread counts [1,2,4,8,16], evaluate exactly the historical formula (cast.float()-base.float()).norm()/base.float().norm().clamp_min(1e-12), then round to six decimal places. In parallel calculate the same ratio with F64 norm accumulation and require relative agreement with the exact value below 5e-13. Record every value and match; a mismatch is retained, never grounds for selecting another thread configuration or changing the tensor.

A match under a tested CPU profile demonstrates one concrete numerical realization of the historical rounded field. It does not identify the unrecorded historical Torch build, CPU or thread count. No behavioral or capability conclusion follows from either outcome.

One scope, one original idempotency key; 90 CPU seconds, 150 cooperative wall seconds, 2 GiB memory and a 180-second outer supervisor. Imports, complete input hashing, tensor conversion, all thread settings and final source/input checks count. Final JSON serialization is followed by the durable process exit receipt. Original results remain unchanged.
