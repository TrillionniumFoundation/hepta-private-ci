# Native Control NDU binding

The opt-in hia-native route of bind_ndu_plan_evaluation_v1 delegates the complete inner projection validation and canonical ordering to control_ndu_binding.hepta. The real production path is planner_ndu::evaluate_prepared_plan_with_ndu, the unchanged public binding ingress, then finalize_plan.

## Original semantics

The exact 2549-byte original function is frozen from bf2a4dcaccf34248cd1da43606d7b14b2b3bf6d4 and is byte-equal to predecessor d5c334f7fb42276ab8aa4f6f070debaf51a52358. Complete original planner, types, tests and callers remain bound by raw size, SHA256 and Git blob. The default Rust function remains unchanged.

Public ingress still checks projection limits before inner digests. The inner order is four required digests; saturating projected count and Pareto count; three stable sorts; first duplicate in evaluated/rejected/Pareto order; set relations; disposition. No input is deduplicated or repaired.

Original bounds remain 128 combined evaluated/rejected IDs, 128 Pareto IDs, 128-byte StableId values, all usize64 counts and nonzero u64 generation. Original opaque evaluation bytes, binding digest encoding and DENY_ALL construction remain Rust.

## Frame and admission

The fixed source is 52552 bytes, reply 57744 bytes and workspace 4096 bytes. Each borrowed buffer remains bounded by 1 MiB. Counts above 128 retain all 64 bits with zero corresponding row regions; count-only original prefix comparisons do not pretend to allocate huge Vec values.

Complete frame validation precedes capacity checks and all writes. Invalid or short-output calls leave all buffers unchanged. Valid domain errors return the complete source echo and a precisely bounded body; bytes after the reply extent stay unchanged.

HIA supplies all three stable source-index permutations and every rejected/Pareto lower bound into evaluated IDs. The optional advisory lower bound targets Pareto IDs. Typed Rust verifies coverage, ordering, exact neighbors, prior errors and disposition constraints before moving complete original objects. It does not sort, search for a replacement answer or invoke a Rust fallback.

## Required evidence

test_control_ndu_binding_abi.py uses both actual symbols, two frozen Rust profiles and the actual typed caller linked to both Control libraries. Its fixed corpus contains 159 raw frames and 134 complete bindings. These are authored inputs, not an execution result.

The frame oracle uses exact original prefix statements and the complete original bind result; index/lower-bound reply projection is explicitly authored Rust framing. Complete inner/public object comparison independently covers original digests, authority and exact errors. Negative ABI checks retain input/workspace/output/tail bytes, full capacity and concurrent maximum frames.

Nine typed tests use actual native replies and coordinated corruption. Original owner suites, the prior prepare-plan gate, feature forwarding, producer admission and platform gates remain required.

Snapshot collection/authentication, NDU owner utility computation, canonical digest encoders, finalization, grant authorization, journal/store durability, target activation and release are still separate owner work. Whole-owner and production implementation claims remain false.
