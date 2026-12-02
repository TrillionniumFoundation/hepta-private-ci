# Native integer ridge certificate qualification

Stats base: `823068b`. Exact proof/Fraction oracle: `c5fbf31`.
Implementation branch: `research/cell-ridge-certificate-20261202-17dd`.

This stage adds a separate child module to the bounded ridge statistics API.
It leaves existing fit/solver profiles unchanged and adds no dependency.
Production code is 209 lines; the separate 307-line test module includes the
independent numerical fixture and binding rejection matrix.

## API and qualified meaning

```rust
stats.certify_affine_gap(&candidate_artifact, ridge_q24)
```

The result bounds the suboptimality of the candidate's stored Q24 coefficients
under the **real affine SUM-ridge objective** for the statistics' fixed feature
space and parent. Its objective coefficient is exactly `ridge_q24 / 2^24`, with
`1 <= ridge_q24 <= 1_000_000 * 2^24`. It does not silently round an arbitrary
f64 plan into that objective.

The candidate must bind the same Cell, encoder, feature/action dimensions,
adjacent generation, uncertainty row/bias and abstention threshold. Action and
value enter the trained output count; uncertainty stays frozen. The receipt
binds source statistics, parent, candidate and lambda, uses its own profile,
and always carries `DENY_ALL`.

The computation uses checked i128 residual arithmetic and an upward-rounded
u128 norm bound. No FP64 or BigInt is used in the certificate path. The result
has a canonical binary mantissa/exponent and an exact threshold comparator,
including safe handling of extreme i32 threshold exponents. Residual products,
bound squares and the certificate's own elapsed time are recorded separately;
certificate work is not described as free or as part of a measured speedup.

The result does not directly bound the actual kernel's truncated-output loss.
The required explicit bridge and its assumptions are derived in
`../cell_ridge_certificate_17dd/README.md`. It also does not establish source
truth, holdout quality, adoption or useful-work reward eligibility. Supplied
receipt fields are descriptive: a consumer must recompute against trusted
statistics instead of accepting an unverified receipt as authority.

## Native gates

An isolated desktop source and independent Cargo target were used. Its checkout
base was `976a066054d7ced46319d8a3d60373b250a46859`, with the exact six listed
source files overlaid to reproduce the published stats base plus this stage.
No production runtime, network service or long experiment was started.

| Command | Result | Wall time |
|---|---|---:|
| `just test -p codex-hepta-neuron --offline --test-threads 2` | 295 passed; 0 skipped | 50.641 s |
| `just fix -p codex-hepta-neuron --offline` | exit 0 | 23.721 s |
| `just fmt` | exit 0; no further change | 0.639 s |

Nextest execution itself was 22.563 seconds; total command time includes build
and setup. Three new tests cover:

- Real stats fit, serialized cold artifact, and the independent Fraction
  coefficient/bound fixture; exact comparisons around the bound, extreme
  exponents and checked arithmetic failure.
- A valid 64-feature/17-output candidate with a 202-bit raw residual norm
  square, including successful actual Q24 inference and the exact oracle bound.
- Exact zero, invalid lambda and incompatible Cell/ABI/dimensions/generation/
  uncertainty/abstention bindings.

## Source identity and final Clippy rewrite

The test-before and test-after source hashes are identical. Clippy subsequently
made one mechanical rewrite in `cell_head_ridge_certificate.rs`:

```rust
// Tested spelling:
squared % l != 0
// Final Clippy spelling:
!squared.is_multiple_of(l)
```

The two integer predicates are equivalent for the already-validated `l >= 1`.
No other source changed during fix/fmt. In accordance with AGENTS, tests were
not rerun after fix/fmt. The final implementation was compiled by the successful
Clippy pass; this record does not mislabel its hash as the pre-fix tested hash.

| Source | Final SHA-256 |
|---|---|
| `cell_head_ridge.rs` | `c6b431cc5982359b4b32b10db5454bab3019fc3b27e8aa504e62638fad6af5ef` |
| `cell_head_ridge_statistics.rs` | `f81b8139ee9759cd9345f1b02d02f712c10b3375438f164f5e5f124d6c1f0c8a` |
| `cell_head_ridge_statistics_tests.rs` | `212d64fdff3d6b6412f087bbb93dd7bb410e67cf1069dcd13debeb9b84d8ab55` |
| `cell_head_ridge_certificate.rs` | `8d69b00790c6c9697f445af337e9e4f7dfb2134087026dfa261c499a6844a44b` |
| `cell_head_ridge_certificate_tests.rs` | `69c9d893263e12e8f3bf7ca6f15de6cd1fa4974a3b59cbc35ab46dbda4b04ce7` |
| `lib.rs` | `155613a751ce14ebc020131218cb63d7c769a858aade838f29d8a0d5e2a985f8` |

The tested implementation SHA was
`43e94b1ae2e742b36db4ced7dbce409b017919e98acc20c6e7266a3bc8be35d9`.
All before/after hashes and commands are retained in `native-test.json` and
`fix-fmt.json`; raw output is in `native-test.log`, `fix.log`, and `fmt.log`.
The existing unused `imbl` patch and `runtime_bound_tests.rs:207` type-complexity
warnings remain; there are no remaining warnings in the new certificate module.
