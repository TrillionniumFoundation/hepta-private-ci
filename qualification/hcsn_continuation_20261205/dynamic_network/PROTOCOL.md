# Eight-cell full-law learning experiment

This new task tests whether the already-qualified delayed probability-law
recurrence can learn useful input and recurrent connections. It preserves the
physical model from PR 8033 and adds genuine supervised learning. It is a
small synthetic memory benchmark, not a multimodal or foundation-model result.

## Fixed model and task

Use eight cells, 26 active nodes, dt=0.025 and two refractory queue locations.
The reset locations remain exactly represented. Every cell has 28 stored
scalars; its probability simplex has 27 degrees of freedom. The queue update
convention is unchanged, so the discrete minimum repeated-event separation is
0.075 seconds; refinement is a separate question. The initial law is the
fixed reset mixture, independent of trainable weights. Input is piecewise
constant over each step. It changes drift, not an externally overwritten
hidden state. Inputs are capped smoothly as u=30*tanh(raw/30).

Each 40-step episode has two independent uniform[-1,1] messages a and b.
The first message and its presence mask last four steps starting at step 0.
The second and its mask last four steps starting uniformly in {14,...,20}.
A query in {-1,+1} is supplied over steps 30..39. The target is a for query
-1 and b for query +1. The five channels are (a,mask_a,b,mask_b,query).
The waiting periods carry zero message and zero presence mask. This task is
defined by discrete data generation and has no HCSN-generated teacher.

For each seed 65201, 65203, 65209, generate 128 training, 64 validation and
256 test episodes from independent RNG streams seed+0, seed+10000 and
seed+20000. Test is evaluated only after validation-selected weights are
fixed. Save all inputs, labels, initial and final weights, validation history,
predictions, timing and scientific invariants. Test loss is never used for
selection or another tuning attempt. A separate verification seed 65199 and
four episodes are reserved for gradient and linear-algebra checks.

## Arms and information parity

1. `hcsn`: price-derived force, price-derived active rewards, learned hidden
   input/recurrent weights and learned linear readout.
2. `hcsn_frozen`: the same initial hidden weights, fixed after initialization;
   exact regularized least-squares readout. This is the no-BPTT comparator.
3. `generic_rewards`: same price-derived force and full probability state,
   with rewards x/M and (x/M)^2. This isolates readout features; it does not
   remove price feedback from the dynamics.
4. `generic_force`: force H=x and polynomial rewards; same grid, delay,
   reset, connectivity and parameter count. It removes both price uses.
5. `tanh_state_matched`: 28 bounded state scalars per cell with fixed
   geometric time constants 0.05..2, diagonal recurrent coefficient 0.5,
   fixed threshold/gain bank and three group-mean readouts. It shares the
   learned scalar input bottleneck and full inter-cell connectivity. It is
   a structured tanh control, not a full dense RNN or Transformer.

Every trained arm has 265 trainable scalars: 40 input, 8 bias, 192 recurrent,
24 readout and 1 output bias. Frozen-HCSN has 25 fitted and 240 fixed scalars.
Both total stored state and trainable count must be reported. The tanh arm
has 224 unconstrained state scalars versus 216 simplex degrees of freedom.
No arm sees extra labels or feedback. No new model-family superiority is
claimed merely from this benchmark.

## Optimization and verification

Fit the initial readout by ridge with lambda=0.01 (unpenalized intercept)
using only the 128 training episodes. Hidden-trained arms then use 80
full-batch Adam steps, learning rate 0.02, standard beta=(0.9,0.999), epsilon
1e-8, whole-gradient Euclidean clipping at 1. Evaluate validation every ten
steps, including step zero; retain the lowest validation loss, earlier in
ties. No early abort for weak performance. Charge initial feature extraction,
ridge, all forward/backward calls, validation and final held-out evaluation
separately. Include setup and serialization in whole-process wall time.

Before training, independently check batched tridiagonal solves against
SciPy dense solves on eight matrices, and 12 random directional derivatives
per trained architecture at central steps 1e-3, 1e-4, 1e-5. The primary step
is 1e-4; require absolute error <=1e-7+1e-4*abs(FD). All probability states
must remain >=-1e-12 and conserve mass to 1e-10 without renormalization.
Record frozen-readout training normal-equation residual. No threshold on
test loss is an acceptance condition for numerical correctness.

For each fixed final candidate also remove only the second-message content
(keep its mask and the true labels), and separately permute the query across
the test batch. These post-selection diagnostic interventions test use of
new information and routing, not independent additional test populations.

NumPy/SciPy float64, one numerical thread, actual execution-host CPU. The
HeptaRuntime discovery requests failed before dispatch in this session, so
no Colab/Kaggle execution is asserted. Future CUDA timing is a separate run.
Source, protocol and dependency hashes are recorded before qualification;
any numerical failure blocks training and requires a separately recorded
repair. Preserve every failure and all declared arms.

