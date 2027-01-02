# Fuel, wall time and CPU: retained21-case boundary

Official source is Hepta329f2fa161091262ae6f24bff91256a66047e4f5:
- hia_agent_service.py b08b506ba8ddb2cdadba24597d446c55dcb52e9f (243296B,14f626182dc44715b00cb706a48e9ece25ab54d93c146916ebbaf6988928c621).
- hia_program_runtime.py fc63fc236a4cbf56e4445c6b7e14ffc5e08feae4 (30899B,db118314608168799a0d2c1210cec04ba38981a329e8da6cf4debcd07b267aa0).
- hia_agent_runner.py c9baec938d93ff7408229f31eb7288cfac1a036f (22432B).

The original native379 PHASE_PLAN left qualification resources UNSET. Root subsequently required the existing Guard48 R2 containment:240/244/245s,1CPU/1GiB, fixed21cases. This is an explicit later binding, not a claim that the old native379 draft had a completed admission.

## Per-case fuel
The foreign-buffer _vm_observation branch fixes steps=10_000_000. Each case starts its own counter. Entry/op/terminator ticks include nested calls.
Old full-field static lower bound10,250,070 made the old path deterministically ineligible. The optimized cap composition is8,396,239 and its conservative declared bound9,250,000, subject to actual derived-Core review. Three original helper cases have separate bounded loops. Fuel is not a Python performance estimate.

## Shared context and reference batches
_hia_evaluate uses context.created_ns + max_total_wall_ms*1e6. remaining_total_ms uses time.time_ns. Both21-case reference batches sequentially share this remaining context deadline. They do not each receive240s.
The context is created before Core capture/import/verify/emit/encoding, so those operations consume the same240000ms.
run_reference_batch uses the normal disposable child. Each child sets CPU soft=hard=ceil(its remaining timeout_ms/1000), AS512MiB, separate PGID and Linux parent-death SIGKILL. Parent communicate has the same wall deadline. Its timeout cleanup may request5s, but cannot extend the independent outer240/244/245 gates.

Worker CPU200/241 and owner5/241 apply to their own processes, not a fabricated200-second aggregate allowance. All processes remain under oneCPU cgroup. Worker virtual AS4GiB, physical cgroup1GiB, SDK child AS512MiB and nice>=15 remain distinct limits.

## Shared native claim
After references, execution_budgets.claim uses max_native_wall_ms=10000. Both native roles share this claim and context remaining time. It is not10s per case or per role.
Warmup0/repetitions1 gives42native calls. Snapshot reset/readback/report child wall costs also consume actual runner deadlines. Raw custody cannot replace wall accounting with function-only timing or add native invocations.

## Unchanged containment and honest unknowns
Success240s, cleanup-only4s, provider245s. Logs65536B; evidence member8MiB; whole evidence64MiB/4096files including final manifest/terminal. Normal runner stdout2MiB/stderr65536B limits also remain. Official artifact/profile/ABI limits must independently pass.
Generation20s/CPU15,16/256MiB is a different task and cannot be pooled with qualification.
No conversion from9.25M ticks to seconds is asserted. No proof that42VM,2compile,42native and complete custody fit total wall/CPU exists. This uncertainty is an experimental question once static fuel and hard containment pass. It does not authorize extra time, pilot cases, subset qualification, altered SDK, selectors or automatic retry.
