# Three-interval root-partition engineering protocol

## Target and status at freeze

This protocol tests one fixed root input `[-0.4, 0.7]`, four supplied-base
complete trajectories and a 23-parameter graph. It includes a learned encoder,
three instantaneous reset intervals with one shared barrier, four scalar heads,
and the expected exponential-utility interface. The heads are engineering
fixtures rather than natural text, sound, image or video decoders.

At protocol freeze, the source has passed AST parsing; the new Torch runtime
gate has not executed. Independent source review precedes runtime execution. The independent 40-case NumPy kernel gate is a
separate completed result and does not establish this bridge's runtime behavior.
There are no model-training updates, RNG calls, scientific quality trials, GPU
requests, hyperparameter searches or changes to the frozen Colab experiment.

## Population objective

For fixed center c and eta>0, use

    J_eta = E[-expm1(-eta*(T-c))/eta] = (1-Z_c)/eta.

Maximizing J has exactly the same population policy ordering as maximizing the
single declared root CE. Its fixed-coordinate gradient is

    E[exp(-eta*(T-c))*partial_T
      - expm1(-eta*(T-c))*trajectory_score/eta].

At eta=0 the continuous extension is E[T-c]. The implemented degree-one
polynomial law-value primitive estimates this expectation directly; no empirical
partition denominator, CE ratio or nested sampling tree is introduced.

[The trajectory CE proof](../trajectory_ce_flattening/README.md) states the
required recursion and risk schedule. For the displayed three intervals the
discounts are all 0.9, so a matching recursive CE uses eta_k=eta_root*0.9^k.
This equivalence is specific to additive reward/cost plus conditional entropic
CE. It is not asserted for a general nonlinear NDU aggregator.

The root-law choice matters. Averaging separate prompt-wise J values need not
optimize the average of prompt-wise CE values when parameters are shared.
Treating prompts as part of a joint root law defines a different risk objective;
a prompt-dependent center can change that joint objective again. The graph
gate uses one fixed input and makes neither substitution.

## Gradient and state conventions

The initial gap carries an encoder softplus. Later gaps are the preceding
detached U values, stored directly. The barrier remains the same parameterized
function across all three intervals. Every conditional reset contributes one
log density to the complete trajectory sum; four heads share that law.

The caller reconstructs physical voltage as barrier-U in Torch for each
payoff/state path. A sampled count or gap is not differentiated through its
deterministic sampling implementation. Drift, volatility and interval length
remain within fixed nondegenerate ranges; these controlled quantities depend
on the recurrent hidden state and the shared parameters.

The synthetic terminal utility is 0.55*mean(heads)+0.45*product(heads).
Each interval also incurs a declared arithmetic cost
0.01*(drift^2+sigma^2+time). This is a bounded fixture, not a measured hardware
cost. The fixed root payoff range is [-0.1,1], with center 0.45. The gate does
not establish a resource-optimal policy or a real output-quality improvement.

The transformed-payoff backward computes exp directly. This preserves its
analytic derivative even when a rounded expm1 value plus one would cancel.
CPU/F64 finite-range guards do not provide a uniform numerical error bound,
including for tiny eta or cancellation. Higher-order requests are rejected.

## Five predeclared groups

| Group | Checks |
| --- | --- |
| density_and_sampling | Broadcast five-coordinate finite-difference gradcheck; tiny softplus gap and exact zero-count barrier score; retained 1e-20 terminal gap and detached samples |
| finite_root_partition | 12 settings of p/beta/eta, each enumerating four complete two-stage worlds; one replica per world; independent Decimal-80 value and three-parameter law/path gradient |
| multistep_neural_graph | Eta 0, 0.7 and 3; all 23 scalar gradients; independent complete payoff Jacobians plus the sum of three physical-score pullbacks; shared law ownership and positive contributions from every interval |
| reductions_and_analytic_payoff | Two conditional branches in a noncontiguous tensor; negative sample axis; direct exp(-50) analytic payoff derivative |
| rejections | 15 illegal inputs/numerical domains plus two higher-order requests |

The standard gradient comparison tolerance is absolute 2e-12 and relative
2e-11. The density gradcheck uses eps=1e-6, atol=3e-6 and rtol=3e-5. The tiny
softplus score is compared with 1 to 1e-10. The exp(-50) derivative uses relative
5e-15 with zero absolute tolerance. All 23 graph gradients must exceed 1e-12
in magnitude on the declared fixture. Complete arrays and all gradients are
retained; a partial or failed gate is not reported as passed.

Pre-execution review corrected one invalid rejection fixture: eta=2000 with
the default two rewards gives arguments near +/-600 and is inside the API's
700 bound. The fixture is eta=3000, giving +/-900 and requiring rejection.
No runtime was performed with the earlier candidate fixture; the API and
finite-domain contract were unchanged.

## Execution and evidence

The workflow pins CPython 3.12.16, NumPy 2.4.6 and Torch 2.14.1+cpu using the
previously verified official-wheel hash lock. Numerical libraries use one
thread, test execution has a 120-second wall cap, and the job cap is ten minutes.
The manifest binds every input Git blob and its source-code commit; the
execution identity records the workflow commit.
The repository's actual `just fmt` entry point is run before the gate.

Each completed group is saved to result.json; exceptions retain the completed
groups, failed group and traceback. Source snapshots, the original manifest,
installation metadata, execution identity, raw logs and results are uploaded
even when the gate fails. Runtime outcomes will be written to a separate
result page, preserving this predeclared protocol.
