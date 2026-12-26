# Decide or ask for exact local terms

Use only [the previous frozen three models and 35-byte packets](../PLAN.md)
and the exposed test split. No fitting. Bind source and model references
before execution. The reference is the uncompressed double-precision
sum of the eight local terms followed by the same tanh network and
sigmoid. Decide true iff probability is strictly greater than 0.5.
Use the exact same within-row summation order when replaying. Distinguish
this reference from the centralized float32 network.

After one round each sender has sent one five-byte shared-exponent
message. Root computes an interval from the actual received bytes and
its own local contribution. Include two verifiers. Primary uses interval
propagation through the two tanh layers and the affine map and sigmoid.
Control uses the Lipschitz bound. If both endpoints of a verifier's
interval imply the same action, accept the approximate probability for
that verifier. Otherwise the root sends one byte to each of the seven
senders and each replies with five little-endian float64 values. The
sender must retain its exact local vector from the current observation,
without recomputation or mutation. Charge this reverse round and all
forward responses. Reject missing or malformed frames and test exact
ties and near-boundary cases. No cross-request caching. Use one trusted
synchronized batch. State what additional framing and identity checks a
distributed deployment would require. Include a batch mask alternative
that sends one request bit to every sender for every original example,
rounded to bytes at sender-batch boundaries of 512, counting responses.
The primary protocol uses the one-byte selective request convention.

Prove the real-arithmetic enclosure and decision implication. Explain
the distinction from a floating-point proof. Check interval inclusion
on every row, exact reference recovery for requested rows, counts of
disagreements before and after replays, and both mean and maximum bytes.
Separate the aggregate function from the approximate probabilities,
report per-dialogue Brier, hit and step-balanced accuracy, mean and
maximum probability errors, realized threshold changes against float32
and fallback rate by class and seed. The primary requires zero remaining
decision mismatches and zero interval misses per seed, mean total bytes
below the one-way 140-byte float32 tree per seed and fewer requests than
the simpler bound on every seed. Include timing and maximum load. A
positive result does not establish safety for arbitrary inputs,
incomplete sends or adverse endpoints.
