# Observable two-stage moment-NDU adapter

Status: source only; no Rust formatter, compiler, tests or scientific calls have run for this package.

## Purpose and model

The existing stochastic finite-NDU solver already computes an entire recursive policy and then reevaluates that selected policy. The new adapter gives it a typed two-decision task whose branches name observations. It preserves each action/observation history as a separate state.

The source task contains the NDU profile, objective/generator/observation/cost contract digests, the initial context, first actions, observed second-stage contexts and complete second-stage action laws. Each terminal supplies a task-loss value and an output contract digest.

These are declared model inputs. The adapter does not invoke an encoder, HCSN integrator or decoder, authenticate a physical observation, acknowledge output delivery, or activate a production policy. Hidden state j is not a separate branch field. The caller still must establish that each observation label is actually observable and that the conditional laws are calibrated.

Every slot has the same supplied delta. There are exactly two decision layers and one terminal layer. No early-stop action is padded with free clock ticks.

## Rates, counts and rounding

A loss_rate_ticks value denotes a nonnegative cost rate divided by 10^10. The existing solver applies delta exactly once. A terminal_loss_ticks value denotes a nonnegative terminal loss divided by 10^10, with utility equal to its negative.

No floating-point-to-tick or rational-to-count conversion occurs here. A caller that converts a physical law or utility must retain that conversion's error separately. The returned finite-policy gap concerns the supplied count/tick model and the existing solver's numerical enclosures.

Each local menu has 1 through 4 entries. Each count row has positive total at most 10^9; every count is a u32. Zero-count outcomes remain fully validated and keep their declared histories. A terminal loss outside the allowed tick domain is rejected even if its count is zero.

Actual physical fees, failed-dispatch fees, planning costs and decoder costs require an execution owner and observed records. A nonzero cost-contract digest names a declaration, not a measurement.

## Structural bounds and identity

At most 4 first actions give 16 second decision nodes. At most 128 terminal nodes are admitted. Thus there are at most 145 nodes, 68 actions and 144 outcomes.

Action identifiers are unique within each state. Observation identifiers are unique within each state/action law. The same observation name in different histories is allowed and those histories remain distinct.

The canonical layout digest includes all semantic digests, initial and second-stage contexts, ordered identifiers, counts, rates, terminal losses and output contracts. Identifiers are length framed and ASCII, at most 64 bytes. The TSV BIND row contains the objective, generator and observation-schema digests plus this layout digest. PROFILE and every numerical row are additionally bound by the existing input digest.

The layout bytes and complete graph bytes each have a 65536-byte cap. The full terminal layer is checked before the graph is solved. All errors return no partial plan.

## Shared work budget

The public existing TSV solver continues to start its counter at zero. Its body is moved without mathematical changes into an in-crate solve_with_counter helper.

The adapter uses that helper with its already consumed admission/assembly counter. The same WorkControlV1 deadline and cancellation token are passed throughout. It does not create a fresh deadline or reset the count before numerical work.

Its admission loops charge at most 214 logical visits and assembly at most 489 rows, giving at most 703 assembly units on the admitted shape. One final charge follows the complete solve. These are logical work units, not CPU instructions or host-cost measurements. Hashing, identifiers, bounded string allocation and formatting are bounded host overhead.

The returned finite_plan.completed_operations includes the assembly prefix. The outer completed_operations includes one additional final charge. The old public solver's result remains unchanged when called with the same bytes and zero prefix.

## Independent numerical anchors encoded in the tests

For delta=1, rho=1, lambda=beta=0, H(u)=2u. The information action costs 1/8 in the first slot and reveals either left or right with probability 1/2.

After left, text gives terminal utility -1/4 while audio gives -2; after right the roles reverse. Each optimal second-stage value is -1/8. The first-stage information value is (-1/8-1/8)/2=-1/8.

The zero-cost blind action reveals no distinction. Both available second-stage actions have the same half/half terminal law (-1/4,-2), giving a second-stage value -9/16 and a root value -9/32. Therefore the full recursive policy strictly pays for information and chooses different second-stage output actions after the two observations.

A separate delta=1/2 anchor has rate 1/4 in both slots and deterministic terminal utility -1. Its second-stage value is -3/4 and root value -7/12. It detects double application of delta or treating a total fee as a rate.

These are finite analytic regression anchors, not a natural-data model-quality experiment.

## Required validation and integration

The seven Rust tests cover complete feedback choice, the rate/time conversion, ambiguous histories/actions, invalid zero-mass terminals, total-count and semantic-binding guards, a shared budget/cancellation, and identity changes when only a semantic label changes.

They contain twelve adapter calls and one additional direct call to the existing TSV solver. Five adapter calls should return a plan and seven should reject. The direct call checks that the adapter's inner count equals the old solver's count plus the assembly prefix. No additional parameter sweep or adaptive retry is prescribed.

Run the repository's just fmt and scoped just test -p codex-hepta-bellman-operator through its actual justfile, preserving formatter/compiler/test failures and the frozen source revision used. No test success is asserted by this source package.

The patch is split into three coherent groups: shared-counter extraction; typed history adapter plus exports; seven regression tests. Publication must preserve concurrent main work and compare the two existing files with their pinned base contents before applying any edit.

The next implementation layer is an execution owner that reserves planning/dispatch costs before work, calls real encoders/HCSN/decoders, and reconciles actual observations and output receipts with the predicted history. That layer is not supplied by this planner-only API.
