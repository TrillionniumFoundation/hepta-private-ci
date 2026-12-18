# Observable finite-cell bridge: exact research API

This wrapper accepts a **known** sequence of finite reference kernels, one fixed initial state, a **known** map from parameter states to output indices, and a requested output probability distribution. It calls the existing frozen terminal adapter after computing the canonical terminal lift.

For the reference terminal law r, output map f, and requested output law nu:

    p[y] = sum(r[i] for i with f(i) == y)
    mu[i] = r[i] * nu[f(i)] / p[f(i)]

Positive nu[y] with p[y] = 0 is rejected before division. If both are zero, the canonical ratio is zero. The wrapper preserves the reference conditional distribution inside each output class. Its exact output KL terms are nu[y] * log(nu[y]/p[y]); the path KL equals their sum.

## Interface

    observable_bridge(reference_kernels, initial_state, state_output_labels,
                      target_output_distribution, coordinate_contract)

All probabilities must be Python int or Fraction; floats and bools are rejected. Labels are nonnegative Python integer indices, including rejection of bool. The output dimension is max(labels) + 1. Unused indices are permitted only with zero target mass. Kernels are square stochastic matrices in the state coordinates. Empty kernel sequences support a zero horizon, with the fixed initial output as the only reachable output.

The returned ObservableBridge retains the frozen TerminalBridge, reference output probabilities, requested output probabilities, exact output likelihood ratios and KL terms. as_dict() binds the complete kernels, initial state, full state-to-output map, full requested output distribution and coordinate contract to an observable-input SHA256. This fingerprint distinguishes two different observable contracts even when they induce the same terminal lift.

The implementation materializes full finite tables and exact Fraction values. It imposes no fixed cap on the number of states, output indices, horizon, rational bit length, memory or running time. Arithmetic cost grows with these quantities; a finite input alone is not a resource bound. No scalability or bounded-resource production qualification is implied.

surviving_parameter_state_support reports positive-mass finite states. A hard output event may leave several parameter states: the independent example retains states 1 and 2 with probabilities 2/5 and 3/5. The wrapper does not identify historical weights. The coordinate contract is supplied by the caller; hashing it does not authenticate the source of a model, map or kernel.

## Frozen dependency

finite_cell_bridge.py is unchanged:

- SHA256: 60ca057733951f8eddb1585a275b4a312a90b212cdeba7bee1f95b862d3f79a5
- Git blob SHA1: c0e341671dc2f1dcd5aae6c4b0cd122da6f814b7
- Size: 8728 bytes

The original execution imported it from /tmp/pft_finite_bridge_independent_20261217/finite_cell_bridge.py. The portable bundle includes a byte-identical copy under frozen_dependency/ and preserves the original execution receipt.

## First qualification

The first execution passed 15 tests. Tests independently enumerate all 64 three-step paths of a sparse four-state fixture, compare every path probability with the output-conditioned reference tilt, and group exact rational logarithmic terms to compare path and output KL. Additional tests cover a hard output with multiple states, unreachable support, zero mass, zero horizon, gaps in output indices, state and output permutations, snapshot mutation, source/target/coordinate fingerprint binding, and malformed labels, probabilities, initial states and kernels.

Run the frozen qualification in a new receipt directory:

    python -B qualify_observable_bridge.py \
      --core-directory frozen_dependency \
      --output qualification_attempt2

The runner checks source identities before and after execution and refuses to overwrite a receipt directory. The recorded elapsed time describes only these small exact reference tests. There are no model calls, native HIA execution, physical decentralized training measurements or large-model efficiency claims.

