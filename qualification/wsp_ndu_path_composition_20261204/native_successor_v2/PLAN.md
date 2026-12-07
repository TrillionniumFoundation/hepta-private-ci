# Native Q32 path qualification — fixed successor plan

The preceding eight exact Python counterexamples are already disclosed. This
successor closes one implementation question: do the same finite path semantics
match the actual `codex_hepta_ndu::evaluate_recursive_utility` implementation?
It does not optimize another policy, modify a model, enable a different guard,
or requalify a previously rejected Q147 candidate.

## Frozen native task

Call the original function on ten fixed paths:

- Positive/negative half-unit products with terminal raw +/-3 and discount 1/2.
- Positive/negative even half-unit products with terminal raw +/-1 and discount 1/2.
- The original 512-event half-discount path with terminal raw 3.
- The original three-event mixed-discount path (it reaches bounds without
  necessarily projecting; the exact projection count must be reported).
- Three one-event paths with instant 1/2, discount 1 and terminal -1, +1 or 1/4.
  Their outputs support the fixed external distribution/mean counterexamples.
- An ordered two-event path with instants [-1/2,+1/2], unit discounts and terminal
  1. Per-step projection differs from projecting only the final unbounded sum.

All bounds are [-1,1] in represented signed Q32. Supply unique, deterministic,
synthetic event/outcome/context hashes. These identities exercise binding; they
are not independently authenticated observations. The native API evaluates
individual paths and does not accept probabilities or distributions.

The independent Python readback must compare every raw utility word, every
projection count, all ten reconstructed receipt digests, and DENY_ALL authority.
It uses exact integer/Fraction arithmetic and independently formed receipt bytes.
It also checks the discount-aware rounding bound against the real *clipped*
recurrence on the same represented inputs. The external probability mixtures
use exact 1/2, 1/4 and 3/4 weights. No native distribution or global stochastic
optimizer is claimed.

## Source and build boundary

Archive all original files from the pinned `hepta-types`, `hepta-contracts` and
`hepta-ndu` crate directories, plus the original workspace Cargo manifest/lock.
Every source byte is preserved. Generated isolated Cargo manifests point their
library paths at these original sources and retain actual runtime dependency
features; dev-only dependencies and unrelated workspace members are omitted.
This qualifies the actual library implementation, not the complete production
workspace configuration or its full CI.

Pin direct registry versions to those recorded in the original lock. Resolve
the isolated transitive lock **offline**, retain it, then build with `--locked`.
Record the exact compiler, Cargo version, resolved lock, source manifest, binary
digest, stdout/stderr and durable execution receipts. Do not install packages,
patch original Rust code, or silently replace a missing dependency.

No authenticated matching precompiled target was found. The cloud executor has
no Rust compiler; the already available ROG Rust 1.95.0 toolchain and warm registry
are used for this small isolated one-core build, with nice 19 and memory 2 GiB.
The aggregate lock/build wall budget is 120 seconds; native execution 15 seconds;
outer durable supervisor 180 seconds. TMPDIR stays inside the owned qualification
directory because /tmp previously encountered a quota constraint. No GPU is used.

One sealed build/run attempt is planned. Preserve an observed build failure and
diagnose the actual dependency facts before a separately recorded successor.
Never count a compiler success as semantic success. The final result requires
the independent readback; no source, fixture, threshold or expected relationship
will change in response to native outputs.
