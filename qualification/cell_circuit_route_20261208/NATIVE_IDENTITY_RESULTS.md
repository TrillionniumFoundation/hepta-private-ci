# Exact identity and native integer rounding qualification

The v2 research profile consumes the actual encoder digest and recomputes each
native head digest from the supplied Cell identity, generation, dimensions,
parameters, and abstention threshold. It requires every expected head digest.
The old preimage-based v1 profile is preserved. This is numerical qualification;
the driver does not confer original-owner or publication authority.

Actual native executable SHA-256:
`5ad21489c010418602f72e5d310eb648495e1ef641cb8675d1f0b88c22885a27`.
The build used the already qualified Cargo application-profile libraries.
Cargo took 1.994564708 seconds; linking took 5.030520042 seconds. These costs
are separate from the repeated native calls and from any model encoder cost.

Two previously exposed cases were executed under both representations. Their
selected edge, decision digest, child head/action digest, logits, and Cell ID
matched exactly. Six actual pre-execution refusals covered changed generation,
encoder, Cell ID, weight, absent expected digest, and ambiguous preimage/digest.
Every refusal preceded creation of a Circuit store. They are known controls,
not independent semantic evaluation samples.

An initial upload refused a stale pre-format source hash before any mutation.
The original refusal is retained. The subsequent upload used the actual sealed
source bytes and succeeded; no source-integrity gate was relaxed.

## Independent rounding counterexample

For Q = 2^24, the native accumulator computes
`trunc((sum(weight * feature) + bias * Q) / Q)` once, toward zero.
The earlier student emulator instead added bias after truncating the dot
product. Those operations differ when the sum crosses zero. Actual native
controls established both cases:

| Feature | Weight | Bias | Old first logit | Actual native first logit |
| --- | --- | --- | --- | --- |
| -Q/2 | 1 | 1 | 1 | 0 |
| Q/2 | 1 | -1 | -1 | 0 |

The second action logit was zero. Native uncertainty did not abstain, but the
separate strict unique-maximum semantic rule correctly returned no action.
The corrected student replay reused the exact same fitted parameters and
training features. The original numerical result remains in the study record.
These counterexamples do not imply that the actual sampled student's actions
changed; that question is answered by its separately recorded replay.

## Evidence

`native/NATIVE_IDENTITY_AND_ROUNDING_V1.tar.xz` contains 72 individually hashed
files plus its manifest: exact source, build receipts, native stores, process
outputs, the refused upload, and rounding controls. The archive SHA-256 is
`e52c6e56853f298f3ecf26f1c7c7c427302dd26b43699c7249c516ec99efbb26`.
The executable is retained on the qualification host and identified by hash;
its 51 MB bytes are not duplicated in this repository archive.

No HIA change, main merge, production adoption, or learning-utility claim is
made by this stage. Mixed-generation composition remains a separate contract.
