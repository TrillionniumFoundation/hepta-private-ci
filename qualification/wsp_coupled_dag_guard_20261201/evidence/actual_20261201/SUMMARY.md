# Coupled DAG guard: one completed public execution

The original official job completed one compilation and one process containing three public controls. All three passed. The original outer and inner archives have independently passed whole-file SHA-256, every member CRC/size/SHA, source/protocol equality, and official-console versus artifact log equality.

- Execution source: `aea91fb17d63791d5128a2b88e2e9629b9499981`.
- Frozen protocol: 13,790 bytes, SHA-256 `a40491d43840e8905abc868a8b12945dfef74c0c2b0db89935503415a8f3a030`.
- Original PR 7804; run 46591402903; job 142449870852; run number 1 and attempt 1.
- Original artifact 15459885897: 2,063,131 bytes, SHA-256 `f5fe05389c826b33207db28d302237db78db99f36007eb8eaafe40edf91bbf8a`.
- Original inner archive: 2,058,543 bytes, SHA-256 `ae9cc86e4cee7c6d1310cd063c8d3f1a3966ad6491187f89bbe2e21d7f443de9`.
- The outer ZIP has 6 members; the inner ZIP has 25 members, including its complete manifest.

## What the controls establish

The first control uses independently evaluated reward/transition corners. The original two-envelope root lower bound is −8/5. Shared physical-action cancellation gives the coupled interval [2/5, 3/5], which contains every independently computed corner gain. This is a strict improvement for that fixed manufactured instance.

The second control checks both signed interval products: a negative child gives [−3, −1/2], and a child interval crossing zero gives [−2, 2]. A different-action example retains [−1, 1] and has an actual corner gain of −1, so equal nominal transitions do not permit false cancellation. The declared nonnegative weighted-DAG domain permits transition upper bounds greater than one.

The third control checks failures after original certification. A new-pass budget stop retains a complete child row; an upper-bound overflow at 2^127 retains the completed original lower-bound certificate and current-row observations; a final-return budget stop returns no new certificate. Reusing a populated progress object refuses before another original guard call.

The original stderr retains nine complete progress records: four newly returned coupled certificates and five diagnostic refusal prefixes. There were nine coupled API attempts and eight original guard calls on these new fixtures. The old four-control suite was not rerun.

## Scope and premises

This is an exact, checked-i128 rational implementation for a declared finite forward DAG. The entry point first calls the existing guard on the same immutable inputs and creates its own private verified pair. Callers cannot substitute an unrelated certificate.

Same-action cancellation requires a common physical reward, transition row, and successor-coordinate meaning, not merely a matching action identifier. Those are explicitly declared external premises. Supplied reward/transition error bounds remain conditional claims about the real model; this work does not estimate them. Necessary row-interval intersections do not prove general joint feasibility.

The new interval intersects the original interval and therefore cannot weaken it when the premises hold. Different-action refinement is not implemented. Overflow, budget exhaustion, missing declarations, and inconsistent intersections may make the result inconclusive. No production authorization or empirical real-model safety/quality claim follows from these controls. No model, gradient, fresh world, or private data was used.

## Costs and retained failures

The original complete outer waited cost is 2.555853107 CPU seconds and 42.435846438 wall seconds. This includes the child chain and must not be added to the nested stage totals. The controls alone used 0.002881 waited CPU seconds; compilation and compiler-identity stages are recorded separately in the original result.

Independent artifact readback used 0.359341282 self CPU seconds and 1.004984637 wall seconds. An earlier download reference had already expired and returned HTTP 403 with zero archive bytes; its failed readback cost, 0.095932991 CPU seconds and 0.277247445 wall seconds, is separately retained. Only the official reference for the same immutable artifact was refreshed. The scientific job was not replayed.

A local ENOSPC preparation failure and one unsupported raw job-metadata URL are also preserved. Receipt/interpreter tails and subsequent Git retention are outside the measured fields as explicitly stated in the original receipts.

## Complete original artifact

`ORIGINAL_ARTIFACT.json` identifies the original ZIP, all 32 ordered base64 files under `original_zip/`, exact offsets, decoded and encoded sizes/SHA-256, and immutable Git blob identifiers. Decode each file after removing its single final LF, concatenate in catalog order, and require the full ZIP's original size and SHA before extracting it. Nothing needs to be compiled or executed to restore the original evidence.

`READBACK.original.json`, the full official job log, original control streams, owner finals, source pins, and transport failure receipts are retained alongside this summary. The small summary is not a substitute for those originals.
