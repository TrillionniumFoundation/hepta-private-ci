# Independent mathematical and implementation review

Reviewed `model.py` SHA-256:
`e24dd3073101785d361a573b9d548a0c766089c867789483696e960e0ea4193a`.
Review concerns the model and protocol; it precedes the training runner and
does not assert a successful learning outcome.

## Findings

No blocking error was found in the transition orientation, reverse solve,
absorption derivative, feedback gradient, or constant feature offsets.

- The forward tridiagonal system is `Id-DT*K` for the active column
  generator K; the transpose solver correctly interchanges its upper and
  lower off-diagonals.
- `reverse_step` includes both the implicit solve contribution and the direct
  derivative of the killing rate. Reset mass pulls back through the old queue
  head, while the remaining queue adjoints shift in the correct direction.
- The smooth drive cap contributes `1-(u/30)^2`. The full recurrent feature
  pullback is added to the old state, rather than omitted or added to the new
  state. Batch averaging occurs once in the final loss derivative.
- Initial probability state is the fixed reset mixture, independent of all
  trained parameters, so the absence of a stationary-initialization derivative
  is correct for this experiment.
- Subtracting `[0.2,0.6,0.5]` from every state's feature row yields the intended
  constant offset because each cell's active-plus-queue mass equals one. Its
  derivative on a legitimate zero-mass state perturbation is zero. The same
  feature matrix in the forward and reverse operations preserves this fact.
- The `tanh_state_matched` arm overwrites the price feature matrix and uses its
  separately declared group means. Its local derivative includes both the
  identity leak and the derivative of the diagonal recurrent term.

## Independent numerical checks

Python/NumPy/SciPy float64 on the current execution CPU. The reviewer used seed
40051206, initialization seed 8216, three independent random input sequences
of length nine, and a single normalized random direction through **all** model
parameters per trained arm. Centered finite differences used step 1e-4.
These short independent checks supplement the broader protocol qualification.

| Arm | Adjoint directional derivative | Centered finite difference | Absolute error |
|---|---:|---:|---:|
| hcsn | 0.0007702004870623839 | 0.0007702004869991619 | 6.33e-14 |
| generic_rewards | 0.008237709361192542 | 0.008237709361591516 | 3.99e-13 |
| generic_force | 0.003309589951643623 | 0.0033095899516777383 | 3.42e-14 |
| tanh_state_matched | 0.15555333160970525 | 0.15555333160999218 | 2.87e-13 |

Forward and transpose batched solves were separately compared with 48 SciPy
dense linear solves, reconstructing K from its physical rates. The maximum
absolute difference was zero at the returned floating precision. The sampled
drives were uniform on [-29,29].

The three probability-model runs preserved mass to 4.45e-16 and produced no
negative state. For independent Dirichlet probability states, the feature
matrix expression was compared with the explicitly offset three-channel
formula; maximum absolute difference was 5.56e-16.

## Interpretation conditions

The 26 active nodes and two refractory slots give 28 stored scalars and 27
independent probability coordinates per cell. The tanh bank has 28 independent
coordinates. The protocol reports this difference and does not identify eight
cells with eight scalar states.

The implemented arms separate changing the rewards while holding financial
force fixed, and replacing both force and rewards. They do not form a full
two-by-two factorial comparison: generic force with financial rewards is
absent. Results can therefore establish these declared pairwise differences,
but cannot estimate every force/reward interaction.

Fixed scales differ between the probability channels and tanh group means.
They are fixed before labels, which prevents data leakage, but they remain
part of the architecture and optimization comparison. Whole-gradient clipping
and Adam do not make feature scaling irrelevant. A quality or speed advantage
on this benchmark should be described for these exact parameterizations.

The source is a discretized probability-law model with end-of-step release;
the min repeated-event spacing is 0.075 rather than 0.05 seconds. Numerical
qualification demonstrates gradients of this recurrence. It does not replace
space/time convergence analysis of the continuous diffusion.

## Related inverse-operator review

The independently developed `resolvent_inverse/operators.py` uses
`kappa=(mu+sqrt(mu^2+2*r*sigma^2))/sigma^2` for lower first passage, with a
stable rationalized branch for ordinary negative drift. Its drift inverse
`mu=sigma^2*kappa/2-r/kappa` and two-resolvent linear system have the correct
signs. Its finite-horizon expression uses the same generator; its discounted
renewal count includes the refractory discount exactly once per later cycle.
The explicit rejection of a declared finite observation horizon is necessary:
the infinite-horizon inverse cannot be applied to censored observations.

Those inverses identify a restricted constant-coefficient first-passage law.
They do not identify the nonlinear spatial force, a general He–Xiong contract,
or an entire recurrent network from its final outputs. The original paper's
finite-maturity formulas and equity smooth-pasting condition do not imply such
global network identifiability.
