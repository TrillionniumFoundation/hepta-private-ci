# Reset scalar optimization with independent Rust verification and artifact recovery

An analytic Reset law can avoid repeated training only when the optimized
quantity, parameter bytes, physical assumptions and verifier agree. This
qualification closes that chain for one explicitly declared scalar fixture.
It does not authenticate a market model or adopt a production candidate.

For drift -1/2, volatility and discount 1, running reward x, reset cost
1/20+r²/4, and r in [1/4,3], renewal decomposition gives

    V_r(x) = x - 1/2 + exp(-x) K(r),
    K(r)   = (r - 1/20 - r²/4) / (1 - exp(-r)).

Maximizing K optimizes gross value at each fixed finite initial state in
this family. A positive fixed edit fee still prevents an all-state net
improvement claim on an unbounded state domain. The declared initial
belief and fee are therefore part of the contract, and the no-edit choice
is compared explicitly. `inputs/THEOREM.md` gives the derivation, conditions
and scope; the independent math review is included beside it.

## Actual observed results

| Stage | Result |
| --- | --- |
| Bounded scalar search | 100 distinct serialized F32 candidates; 107 splits; 108 leaves; 0.068775 s before publication |
| Actual candidate word | little-endian `3767bd3f`; exact 12412727/8388608, displayed 1.4797123670578003 |
| Global objective-gap upper | 6.901636853874578e-9, below the fixed 1e-8 target |
| Declared-belief gross gain lower | 0.0986170461479097 |
| Net gain lower after declared fee 0.01 | 0.0886170461479097 in unitless fixture utility |
| Independent Rust verifier v2 | 10 unit tests plus 1 original positive and 29 adversarial negatives passed |
| Native build qualification | fmt, locked release build, tests and clippy passed; 31.221561 s total |
| Verification of original certificate | 0.193159 s; exact rational arithmetic, no producer execution |
| Isolated MCP artifact bridge | 8 actual RPCs, 3 scenarios passed; 0.902774 s |
| Recovery | complete original 76-byte safetensors artifact and SHA recovered in all 3 cases |

The displayed objective numbers are summaries of exact rational bounds.
The acceptance computation uses integer fractions and the exact serialized
F32 value, rather than these displayed decimals or a floating exp kernel.
The fixture fee is not a measured compute cost or USD denomination.

## Independent verification and actual bytes

The producer covers the original compact domain with a full interval
partition. A positive Taylor series and a geometric tail bound enclose
exp(-r) with rational arithmetic. The Rust checker independently recomputes
the objective and derivative bounds, partition coverage, global gap, belief
value, baseline and fee. It checks the physical contract and binds the four
parameter bytes, original certificate, plan and named source identities.
It never imports or executes the producer. All source-execution, production
and market-authentication authority fields remain false.

The adversarial controls alter bounds, interval coverage, F32 words,
physical assumptions, costs, belief, authority, plan and source identity.
Relevant cases rebind byte checksums, so they exercise the mathematical and
semantic checks instead of merely tripping an old digest.

The bridge uses the previously qualified full Rust Runtime artifact owner
and the new Rust checker. It actually patches a newly created scalar
safetensors fixture, reads the published bytes and verifies those bytes.
A forged zero-gap certificate is rejected by independent arithmetic; a
different actual F32 word is rejected by certificate-to-byte binding. Every
verification exit restores the original bytes through the native immutable
artifact owner. Idempotent artifact reuse is recorded as reuse.

The two Rust components are joined by the Agent script in `native_bridge/`.
The Reset checker is not yet a registered native Runtime guard, and this
qualification does not establish whole-bridge crash recovery or atomic
certificate-gated incumbent adoption. No incumbent pointer changes.

## Evidence layout and review stages

This is an additive qualification archive outside `codex-rs`, with these
independently reviewable stages:

1. `inputs/`: theorem, prospective plan, producer, original certificate,
   exact four-byte baseline/candidate files and durable execution receipts.
2. `checker/`: standalone independent Rust implementation, lockfile,
   typed contract, adversarial harness and actual v2 evidence.
3. `native_bridge/`: bounded orchestration source, exact execution request,
   actual MCP transcript, parameter/recovery receipts and terminal evidence.
4. `history/checker_v1/`: the first qualified source and its original
   evidence, preserved without rewriting. v2 factors source-identity helpers
   into a separate module and was independently rebuilt and requalified;
   its exact positive output differs only in that bound source identity.

`MANIFEST.json` pins every included file except itself. `ASSEMBLY_AUDIT.json`
records independent checks of the preserved source/input digests, certificate
bytes, v1/v2 output parity and bridge receipt/transcript identity. These
assembly checks do not replace the original runtime qualification.

The existing Reset-kernel diagnostic transport repair is separately reviewed
in PR #8001. Its finite multiprecision checks and this exact scalar bound
have different scopes. A global bound on this fixed analytic objective does
not qualify a floating stochastic kernel or the complete neural network.

## Reproduction and integration boundary

Follow `checker/README.md` for the standalone Rust commands and checker
envelope. Its original frozen inputs are the sibling `inputs/` directory.
The archived commands were actually run outside the repository's Rust
workspace. No claim is made that workspace `just test`, Bazel integration,
or production deployment ran for this new archive. Adding a production
crate/guard later must satisfy those integration gates separately.

Rechecking the included original certificate does not require repeating its
search. New producer runs may have different timing metadata and certificate
byte digests; they must be bound as new inputs, never presented as the old
execution. `native_bridge/README.md` states the exact existing Runtime and
checker binary identities, inputs, observed durations and remaining limits.

All experiments used bounded CPU work on retained owned-host data. There
were zero model forward/backward calls, gradient steps, live service changes,
production parameter edits or market-return observations in this fixture.
