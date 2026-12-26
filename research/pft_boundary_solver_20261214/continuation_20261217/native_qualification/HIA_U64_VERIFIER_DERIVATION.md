# HIA exact-PSD verifier: bounded u64 implementation option

This is a derivation, not an executed HIA implementation or a performance result.

The checked relation is C G C^T = diag(D), with a positive-diagonal lower-triangular integer C, nonnegative D, n <= 65, |G_ij| <= 2^70, at most 5120 bits per C coefficient and at most 10240 bits per D coefficient. The current Rust implementation verifies this relation modulo a deterministic prefix of distinct fixed primes 2^30 < p < 2^31. A residual bound B = max(2*bC + 70 + 2*ceil(log2(n)), bD) + 1 implies that floor(B/30)+1 primes suffice. At the declared limits B <= 10325 and at most 345 primes are needed. No modular inversion of C is required; C may be singular modulo individual primes while remaining invertible over the rationals.

## Remove the verifier's need for native i128/u128 arithmetic

For a canonical base-2^32 word w and residue 0 <= r < p, the Horner update (r*2^32+w) mod p has an intermediate strictly below 2^63. Thus each arbitrarily tall witness coefficient can be reduced using only bounded u64 arithmetic.

For residues r,a,b in [0,p), reducing each inner-product term gives r_next = (r+a*b) mod p. Its intermediate is at most p(p-1), hence strictly below 2^62. The existing u128 inner-product accumulator can therefore be replaced by per-term u64 modular reduction without changing the exact mathematical relation.

G itself exceeds u64 at the allowed bound. Encode each signed Gram coefficient canonically using up to three base-2^32 words and a sign, check the 2^70 magnitude limit on these words, and reduce through the same Horner loop. Exact symmetry is checked on canonical words. Canonical signs, leading-word rules and dimension bounds remain mandatory. No floating-point operation is needed for this verifier.

The nonnegative diagonal and invertible C then establish positive-semidefiniteness and the exact rank of G once the CRT residual identity has been checked. This statement does not establish finite-row realizability of declared moments, checkpoint/data provenance, an independently useful parameter update, or identifiability of all model weights.

## What would constitute useful HIA qualification

An implementation would still need qualified u64 addition, multiplication, shifts and remainder; bounded arrays and canonical decoding; the same fixed prime sequence; and the identical acceptance/rejection relation. Testing would use byte-identical valid and tampered fixtures against the frozen Rust verifier and would measure parsing, residue conversion, both matrix multiplications, every prime and output overhead.

Reducing each term uses more remainder operations than the existing accumulated Rust loop. A speed advantage is not implied. The exact witness generator still uses larger arithmetic and must be measured separately. A successful HIA verifier would be a concrete portable validation component for decentralized updates, not a solution of whole-model inversion from a prompt and answer.

Source reference: codex-rs/hepta-neuron/src/head_exact_psd_math.rs and head_exact_psd_primes.rs at hepta-private-ci commit 4a2595e6eef90d4e2340a044247bf2db0d1fcf81. The current runtime/Hepta implementation boundaries are documented in CROSS_REPO_HIA_AUDIT.zh-CN.md.
