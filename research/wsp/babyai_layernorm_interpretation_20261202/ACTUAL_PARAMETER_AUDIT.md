# Exact tail-parameter audit: global sufficient certificate unavailable

The single parameter-only audit completed successfully. It did not execute a model, construct an environment, read any final seed, calculate new activations, or perform optimization. The original durable process reported successful exit zero with complete durable output.

The published, gauge-only and fixed-epsilon FC-only checkpoints have exactly the same LayerNorm and head tail words. All 256 LayerNorm bias values are nonzero. Every associated head column contains action contrast, and the seven head biases are not all equal. Therefore the global sufficient action-invariance condition in PROOFS.md does not hold for these checkpoints. This is absence of that sufficient certificate; it is not evidence of a changed action.

The actual architecture is LayerNorm followed by ReLU and then the linear head. Even the hypothetical no-ReLU offsets are unequal, but they are not used as a circuit proof. Exact dyadic arithmetic produced all 21 unordered pair residual enclosures. Three of the 42 directed residual lower bounds are strictly positive, which certifies those ordered comparisons under ideal positive contraction if already won. The remaining comparisons require state-dependent margins. This partial result does not supply a full-policy guarantee.

The exact private result includes offsets and fractions that may reveal tail parameters. Only aggregate counts, source identities, cost and result hashes are published here. Existing F32/Half qualification is separate evidence about observed executions and is not upgraded into a global floating-point theorem by this audit.

## Provenance and cost

- Source commit: 9b62daf92c520f8f555c81510fd0aa358e48098b.
- Source SHA256: fd75ff19cd0c32d43bf2e64a8ec5427945d8f49379d4158645431447ad333d0e.
- Private result: 62,296 bytes, SHA256 3540dbc93efc274d18ba33bca94648f4081bbd1e272310cb9b6d7012ea4a36f8.
- Private input seal: 812 bytes, SHA256 9d58edbd98417c8a64a365794f59246cca9269d4c80aa54377d76d0a353e5568.
- CPU: 0.12070883600000001 seconds; wall: 0.14489546499680728 seconds; maximum RSS: 39624 KiB.
- Three checkpoint archives read: 13460232 bytes total.
- New model forwards, optimizer calls, activations, environments, and final-suite access: zero.

The final comparison family, selected candidates, endpoint definitions, execution backend and statistical gates remain unchanged. This explanatory audit creates no additional final-evaluation condition.
