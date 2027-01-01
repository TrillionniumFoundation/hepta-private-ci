# Native interfaces fixed before scientific execution

```text
comparison preflight INIT FIT NEWOUT
comparison initial INIT FIT DEV PREFLIGHT_OUT NEWOUT
comparison arm ARM INIT FIT DEV PREFLIGHT_OUT NEWOUT
```

ARM is exactly `bp_search`, `direct_search`, or `plain_bp`. Every arm is a new
process starting from INIT. Preflight performs 64 effective-coordinate FD
comparisons, zero-apply identity and frozen134 checks; it does not read DEV.
Initial evaluates common fit256/development1495 once. Every arm evaluates
fit256/development1495 after its fixed24 rounds only. Each stage creates NEWOUT,
writes WORK.json and SUMMARY.json, and retains partial counters on failure.
Successful preflight writes PASSED and exact initializer bytes for later native
comparison. The external owner binds binary/data/source/preflight SHA256.

## Coordinates

`coordinates::Effective=[[f64;8];4]`; each upper-cell row is
`[bias,self,cross0,cross1,cross2,cross3,positive_call_gain,positive_risk_gain]`.
Only these32 raw positions may change; all134 others remain bit-identical to
INIT. GAIN_MIN=1e-8 applies initially and to candidates. Stable softplus inversion
is used only for changed gains; zero edits leave every raw bit unchanged.
Functions are extract/install/shifted/effective_gradient/cap_direction/
frozen_equal/parameter_index. Shared whole-vector direction cap is infinity
norm .01. Taus are `[-1,-.5,-.25,-.125,1,.5,.25,.125]`, including tie order.

## Direct proposal

```rust
pub struct Proposal {
    pub direction: coordinates::Effective,
    pub usable: bool,
    pub reason: String,
    pub counters_json: String,
}
pub fn propose(
    network: &network::Network,
    current: &coordinates::Effective,
    labels: &[usize],
    primals: &[network::Forward],
    directory: &std::path::Path,
) -> Result<Proposal, Box<dyn std::error::Error>>;
```

The driver provides32 already-computed retained forwards. Step.state is
post-step; Step.observations is old-state. Direct does not repeat base forwards.
Directory is an empty directory created by the driver. Direct returns one
uncapped delta `c_fitted-current`, not four candidates. It saves target,
reachability, forced-law and ridge diagnostics there. Its counters exclude
driver-owned base forwards and include all internal attempts/successes.
Expected infeasibility returns usable=false; unexpected errors save partial
diagnostics then return Err. No body BP/JVP/VJP is called.

Fixed direct settings: feature cap .02, lambda_f=lambda_drive=1, per-example
uniform reachable beta, current-coefficient anchor, positive gain floor1e-8.
The driver then applies the .01 direction cap and eight actual free rollouts.

## Records and accounting

Each arm saves INITIAL, UPDATE_00..23 and FINAL raw arrays. Every round saves
sample indices, baseline predictions/features/logits/loss, directions, applicable
raw/effective BP gradients, requested/installed coefficients, all candidate
records/prediction CSVs and selection. Invalid candidates have rejection records
and no fabricated logits. Plain BP has one legal capped update without an
improvement gate, no artificial candidate queries, and separate counter scope.
All chosen/unchosen legal search candidates are evaluated; ties keep tau order.

Counters separate retained/omitted forward attempts/successes and actual steps,
VJP attempts/successes/reverse steps, candidates and evaluations. Direct's
internal counters remain separate. Work snapshots are updated around expensive
calls, with unfinished operations explicit. Stage time includes outputs;
nested intervals must not be summed. No compiler/model/training runs before
the root publishes frozen source and protocol.
