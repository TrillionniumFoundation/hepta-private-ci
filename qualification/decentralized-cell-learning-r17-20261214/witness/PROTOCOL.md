# R17 fixed-snapshot residual verification protocol

Written before implementing or executing this package, 2026-12-14. This is a
mathematical and local numerical component. It creates no network service,
production grant, global risk owner, training reward or consensus work credit.

The task is to verify a worker's claimed residual R and column squared norms u
for the immutable equation R = G Q - D T. G/T are already trusted, versioned
statistics of the same feature/target/sample state. The receiver obtains Q/R
once per proposed version, checks their dimensions and integer bounds, recomputes
u exactly, and binds all inputs before a fresh verifier challenge. Hash binding
is a computational immutability assumption, not evidence of data provenance.

Use prime p = 2^61 - 1. Require every true and claimed R entry to have absolute
value less than 2^55; the profile must establish the true bound independently
from bounded G/T/Q/D. Two independent uniform vectors in F_p^k check
G(Q v) - D(T v) = R v. A wrong bound or unsupported input is a refusal.

Derive the per-fixed-claim error bound p^-2; distinguish it from deterministic
proof, useful task performance, public verifiability and valid source statistics.
Require commitment before fresh challenges; count every attempted claim, not
only published successes. Repeated observations of the same receipt are not new
independent evidence. An authenticated current receipt may be cached only for
its exact state, schema, generation and withdrawal frontier; this prototype does
not implement that owner or authenticate those fields.

Before outcome inspection, fix the local checks:

1. Enumerate all 625 two-by-two error matrices over F_5 and all 25 vectors;
   each nonzero matrix must pass at most 5 vectors. Record the exact distribution
   of acceptance counts; obtain two-independent-vector probabilities by squaring
   those exact counts, not by treating reused challenges as independent.
2. Reconstruct the already frozen R17 62-by-27 Q24 snapshot and exact residual,
   verify every existing handoff/state/norm identity, and use two OS-generated
   challenges for a local honest witness. Retain the actual challenge vectors.
   This is not a fresh model-quality or adversarial-network experiment.
3. With those retained challenges, check deterministic shape/type/range/norm
   refusal controls and a one-entry residual discrepancy with its matching
   recomputed norm. The latter's observed rejection is only a fixture; the
   general error bound follows from the written linear algebra.
4. Record payload sizes and algebraic operation counts. Do not infer wall-time
   speedup from these counts; no timing or cloud-scale advantage is claimed.

The original 432-byte norms and its 31x raw-payload ratio remain unchanged.
This scheme requires the full residual at initial admission, so it does not
claim 31x communication savings for the entire lifecycle. A later compact
query can reuse a legitimately verified immutable version; changing Q, data,
features or withdrawal state requires a new bound verification and owner action.

Output is create-only and execution under Python -O is refused. All original
protocols, source bytes and benchmark results remain intact.
