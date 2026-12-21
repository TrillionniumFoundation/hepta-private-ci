# Anchored feedback proxy — static preparation v1

The original model, codecs, checkpoints, 96 quality thresholds and previous results remain immutable. This package adds a declared continuous feedback path at the retained checkpoint. It does not claim a hard-codec/F32 derivative or a feasible candidate.

## Implementation

anchored_feedback.py supplies codec-scale feedback and a first-order anchored Function, preserving actual F32 words at exact-zero offsets. anchored_restoration_proxy.py builds the complete original physical quality graph at the retained checkpoint and prepares 48 fresh native VJPs with 48 references and 288 feedback backward callbacks. PROXY_DELTA.patch is a complete diff from the frozen 10725-byte restoration_proxy.py; both complete source texts were reconstructed as metadata.

## Functional scope

test_anchored_feedback.py and run_functional.py define only 14 fixed synthetic requests. The real graph module is not imported. Author source imports, AST, compilation, science and H executions are all zero. The small functional contract is prepared for ROOT review; a normal result would test only these interfaces.

## Still needed for a model experiment

Concrete retained-anchor archives and exact quality pins, original-theta0 radius, protected bytes, fresh gradients, new masked/scaled bases and all 2304 contractions, bounded LP, three checkpoint endpoints, and independent actual media/three-law/96-kappa/filter reception remain separate. This package does not fabricate them.

Storage is normal immutable Git plus complete text fetch. Intended Library directory: /workspace/library-files/.scratch/hepta-private-ci-722d298732ac/full_theta_anchor_feedback_proxy_v1. No local materialization is claimed.
