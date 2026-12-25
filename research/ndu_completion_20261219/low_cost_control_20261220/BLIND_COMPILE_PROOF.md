# Compile the fixed blind greedy policy to a static schedule

The frozen blind actor retains only feature coordinates 90–92: the two
used-refiner flags and the remaining-budget fraction. It sets the other 93
coordinates to zero. Its greedy decisions therefore depend on a finite
control state, independent of the input, sampled text and image candidate.

For this protocol the complete nonterminal state set is

| State | Used flags | Spending before decision | Legal actions |
|---|---|---:|---|
| root | false, false | 5,792 | STOP, T, I |
| after T | true, false | 9,280 | STOP, I |
| after I | false, true | 11,008 | STOP, T |

Each decision costs 288 MAC, the budget is 18,000, T costs 3,200 and I costs
4,928. Executing both single-use refiners terminates without another decision.
The complete graph has three decision states; evaluating all three does not
require a generation input or any target. The compiler uses the same single-row
`float64[1,96] @ weight + bias`, masking, softmax and lowest-index argmax as the
existing runner, preserving the runtime arithmetic shape instead of replacing
it with a differently grouped three-term dot product.

## Global equivalence under explicit conditions

Assume this exact blind feature mask, fixed actor parameters, greedy actor
choices, fixed budget and costs, two single-use refiners, and generator/refiner
functions that do not depend on actor spending. Also assume the actor performs
no RNG draw in greedy mode. These are properties of the frozen source, rather
than inferences from test-set paths.

At any decision, masking maps every possible content state to the same full
96-element numeric row for its control state. Thus the offline compiler and
the runtime receive identical actor inputs and parameters and select the same
action. The first transition is consequently identical. Applying this argument
at either possible second decision proves equality for the whole control graph,
including states outside the compiled policy's own path.

Compile that action sequence once, then run it as a static schedule. Removing
actor calls leaves the selected generator/refiner sequence unchanged. Because
the generator does not read the cost ledger and greedy actor calls consume no
randomness, coupling the initial and refined text draws produces identical
tokens and image pixels path by path, for every admitted input and random
stream. Hence the full terminal quality law is identical, not just its sampled
test average. The result is conditional on fixed deterministic execution of the
same neural operations and the stated source semantics.

The original cost includes `288 * number_of_decisions`. The specialized static
executor omits exactly those calls, saving 288 MAC per execution for immediate
STOP and 576 MAC per execution for every other route. Removing nonnegative
execution costs preserves budget feasibility. These are deployment savings;
the offline compiler evaluates all three states, costing **3 × 288 = 864 Linear
MAC once per compiled actor**, including states not reached by that actor.

Let `S` be the per-execution saving, either 288 or 576, and reuse the compiled
artifact for `N` executions. The original total is `N * original_macs`; the
specialized total, including compilation, is `864 + N * static_macs`.
The net saving is therefore `N*S - 864`.

| Compiled route | Per-execution saving | N-execution net saving | First strictly positive N |
|---|---:|---:|---:|
| STOP | 288 MAC | 288N − 864 | 4 |
| T, I, TI, IT | 576 MAC | 576N − 864 | 2 |

For the three trained T policies, per-execution cost is 9,568 → 8,992 MAC, but
the cold first execution including compilation costs 9,856 MAC. It saves a
net 288 MAC after two uses. With the fixed fee, the corresponding N-use net
utility change is `0.05 / 10000 * (N*S - 864)`, with identical terminal quality
law. The previously stated 0.00144/0.00288 improvement applies per deployment
execution after excluding or amortizing compilation, not to total cold-start
cost. Hashing, artifact loading/writing, feature construction and other
non-Linear work remain outside the stated MAC accounting. No wall-clock
acceleration is claimed.

**Do not reevaluate the blind policy with the cheaper post-compilation budget
flags.** The deployment artifact is the action sequence derived under the
original policy's costs. Reinterpreting that policy under another cost model
is a new policy and is outside this equivalence.

## Qualification and deployment scope

`qualify_blind_compile.py` checks all five constant-route fixture policies and
the three already trained blind policies. It checks all three control states
against the independent masked feature construction on the first two observed
training rows, then compares dynamic versus compiled execution with identical
random streams, actual payload bytes, text draws and measured costs. It does
not train, read test inputs, or read evaluation targets. The general proof
comes from content elimination and the finite-state graph; these checks verify
the implementation and its stated source assumptions.

The original `blind_compile_qualification.json` is retained unchanged as v1
history. `blind_compile_v1_source.tar.gz` preserves its matching compiler,
qualification and proof sources. V2 is qualified only after publishing the
updated source and proof. `qualify_blind_compile_v2.py` writes to a new output
directory, preserves three deployable `blind_static_<seed>.json` artifacts,
and verifies loading each artifact into the unchanged `single_path.rollout`
static path on the first two observed training inputs. It does not overwrite
v1 evidence or run additional test inputs.

`blind_static_artifact.py` binds the trained blind-actor archive, its training
manifest, the frozen generator, original training protocol, this control
protocol, and current implementation source hashes. Loading requires the
expected artifact digest, matching generator bytes and matching frozen source
identities. Deployment reads the stored static route and performs no actor
forward. The artifact records both original and actual per-execution costs,
the separate one-time compilation cost, and the positive-amortization threshold.

This specialization provides a true zero-actor-cost static fallback inside the
deployment policy family. Choosing between an adaptive policy and that fallback
still requires the prescribed validation protocol. The compiler does not infer
global constancy for confidence/state actors from observed constant test routes,
does not remove stochastic actor sampling, and does not establish any HIA or
machine-code compilation result.
