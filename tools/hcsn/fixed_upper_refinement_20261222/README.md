# Fixed physical-time gradient refinement

This deterministic study checks whether the already qualified finite-step temporal VJP behaves consistently as the spatial grid and timestep are refined together. It uses no data, fitted weights or selected endpoint. The frozen scalar and temporal source files remain unchanged.

## Mathematical problem

Fix physical horizon T=0.8, refractory duration tau=0.1 and boundary relaxation rate 5. The four parameters are theta=(0.28,0.30,0.05,0.03). The initial boundary is beta(theta0), with a B3 approximation of a point mass at the fixed physical reset. At time t the prescribed target cost is

    K(t)=theta1+theta2*sin(2*pi*t/T)+theta3*cos(2*pi*t/T).

Each step samples K at its start. The actual boundary relaxes toward beta(K), and the frozen SG/BE/FIFO rule advances the mass. The running observation integral is approximated by a right-endpoint sum of cos(0.7t) Call - 0.4 sin(0.2+1.1t) Risk. The loss also includes 0.13 times cumulative absorbed mass and terminal functional

    0.2*b(T) + 0.31*(y^2 dot active(T))
    + 0.11*(cos(remaining physical refractory age) dot refractory(T)).

The normalized spatial coordinate y is part of this stated functional. Remaining refractory age is dt times the FIFO index plus one. Thus refining the grid does not change the physical horizon or delay.

## Chain rule actually checked

For a step target cost K_k, the contribution to theta1:theta3 is the step's target-boundary cotangent times beta'(K_k) times (1,sin(2*pi*t_k/T),cos(2*pi*t_k/T)). The initial-cost derivative includes both the initial actual-boundary cotangent and the B3 deposit derivative. Every observation, event, moving geometry, release and refractory term goes through the frozen exact discrete pullback.

The two finite-difference configurations, levels 0 and 3, and their step 2e-6 were fixed before execution. Four central differences at each configuration check all four derivatives. This does not reuse the VJP to construct the finite differences.

## Observed results

| Active bins | dt | Steps | FIFO bins | Objective | Gradient with respect to mean target cost |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 16 | 0.025 | 32 | 4 | 0.00438631069 | -0.233436457 |
| 32 | 0.0125 | 64 | 8 | 0.000503912648 | -0.263368277 |
| 64 | 0.00625 | 128 | 16 | -0.000546988491 | -0.279629054 |
| 128 | 0.003125 | 256 | 32 | -0.000838038777 | -0.285940384 |
| 256 | 0.0015625 | 512 | 64 | -0.000928900312 | -0.288286410 |

The maximum scaled finite-difference error was 2.805e-11. Adjacent gradient-vector differences in Euclidean norm were 0.0455637, 0.0230263, 0.00886127 and 0.00342727; their successive reduction ratios were 1.979, 2.599 and 2.586. All five levels are retained. The largest mass error was 2.34e-15 and the largest adjoint residual was 7.78e-16.

The check executed 3,296 forward tridiagonal solves and 992 adjoint solves in about 6.04 seconds on the configured ROG host. This is verification overhead, not a training benchmark or a hardware comparison.

The coarse-grid derivative can be correct for its discrete model while materially differing from a finer-grid derivative. For example, the initial-cost component changes from 0.0885682 at 16 bins to 0.0587595 at 256 bins. The mean target-cost component changes from -0.233436 to -0.288286. Passing a discrete finite-difference test alone therefore does not establish continuum resolution for the 16-bin training pilot.

## Interpretation and remaining proof obligation

Decreasing differences support numerical consistency along this one prescribed refinement path. They do not prove a continuum PDE gradient limit, a uniform error bound over trainable parameters, an independent spatial or temporal order, or convergence for arbitrary input trajectories. The B3 initial/reset distributions, step-end refractory timing and time quadrature all change with refinement as specified. There is no independent continuum gradient oracle here.

A continuous-limit theorem would need uniform regularity/stability estimates for the coupled moving-boundary equation, its delay/reinjection source and the differentiated approximation. Those hypotheses have not been inferred from this numerical table.

## Reproduction

    python tools/hcsn/fixed_upper_refinement_20261222/refine.py --output /tmp/hcsn-refinement.json

Use fresh JSON and NPZ paths. [REFINEMENT.json](REFINEMENT.json) records source identities, every gradient and finite difference, timing, work and tensor hashes. [REFINEMENT.npz](REFINEMENT.npz) retains each target-cost sequence, observation/boundary/event trajectory and terminal mass state. No frozen science source or real-data protocol was modified.
