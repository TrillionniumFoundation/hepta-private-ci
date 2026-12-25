# Fixed-grid continuous threshold cycles

The phase model supports periodic trajectories that cross its lower boundary while retaining C1 channel outputs. This probe evaluates nine fixed regimes and retains every scan, bracket, numerical cycle and check.

The specification was written before execution on the task host. It was not published to GitHub before execution. There is no real-data fitting or selection of a favorable task endpoint.

## Parameter variation

For recovery rates epsilon in {0.1,0.03,0.01}, fix equilibrium position xi=-0.2 and evaluate risk weights B=B_c(epsilon)+{0.02,0.5,2}. The held drive u is coadjusted to keep that equilibrium fixed. This is a weight/drive parameter family. The separate [input-only study](../fixed_upper_phase_20261222/INPUT_STUDY.md) keeps B fixed and varies u.

The fixed model boundary is b=-0.5. Recovery slowing changes model time scales; these periods are not computation hours. The scalar field delay is not a dynamical refractory hold.

## Existence and numerical checks

All nine cases satisfy the previously proved sufficient conditions: a unique repelling equilibrium and a bounded planar flow. These imply existence of a nonstationary periodic limit set. Ten specified section radii are scanned, every adjacent sign-change bracket is retained, and a scalar root is solved in each bracket.

A separate physical-coordinate integration checks the complete cycle against the canonical-coordinate computation. Its divergence integral gives the nontrivial Floquet multiplier, also checked against a finite difference of the Poincare return. All nine resolved cycles pass the orbit, closure and derivative criteria. This finite scan does not prove that it found every possible periodic orbit.

| epsilon | B-B_c | Period | Position amplitude | Floquet multiplier | Crosses b | High-position duty |
| ---: | ---: | ---: | ---: | ---: | :---: | ---: |
| 0.1 | 0.02 | 20.94602 | 0.132322 | 0.973903 | no | 29.69% |
| 0.1 | 0.5 | 21.06305 | 0.635873 | 0.518829 | yes | 29.69% |
| 0.1 | 2 | 21.43812 | 1.691679 | 0.277985 | yes | 29.30% |
| 0.03 | 0.02 | 36.83439 | 0.148142 | 0.954544 | no | 29.49% |
| 0.03 | 0.5 | 37.11070 | 0.705901 | 0.356434 | yes | 29.49% |
| 0.03 | 2 | 37.98022 | 1.910125 | 0.106619 | yes | 28.91% |
| 0.01 | 0.02 | 63.15087 | 0.154174 | 0.923324 | no | 29.49% |
| 0.01 | 0.5 | 64.13283 | 0.738394 | 0.174632 | yes | 29.10% |
| 0.01 | 2 | 67.67507 | 1.997198 | 0.016762 | yes | 28.71% |

High-position duty measures the fraction of a cycle above 80% of its own position range. It is a descriptor of the retained 513-point sampling, with nominal resolution 1/512, not a threshold optimized after seeing a task score.

Six cases cross b. On portions with x<=b the Call output is exactly zero; its first spatial derivative matches continuously across b. These are genuine continuous threshold intervals. Position duty remains about 29%, so this experiment does not establish narrow biological impulses.

## Figure and artifacts

![Retained continuous threshold cycles](pulse_regimes.png)

The figure uses the last corner of the original fixed grid for its waveform, channels and phase portrait; all nine periods appear in the first panel. [plot_probe.py](plot_probe.py) only reads saved arrays. It performs zero ODE solves, parameter updates and task-data reads. [FIGURE_MANIFEST.json](FIGURE_MANIFEST.json) binds the input and rendered hashes and records Call-zero fractions for all nine cases.

[PROBE.json](PROBE.json) and [PROBE.npz](PROBE.npz) retain numerical reports and complete plotted trajectories. The frozen [SPECIFICATION.json](SPECIFICATION.json) and [probe.py](probe.py) define the experiment.

The recorded execution used 164 Poincare calls, 592477 returned canonical RHS evaluations, 30852 physical RHS evaluations and nine scalar orbit roots, in approximately 3.67 seconds. Failed scan calls, if any, remain in attempts and total wall time; the canonical RHS subtotal covers returned calls.

These results establish neither biological fidelity nor task-quality or training-time superiority. Analytic spatial fields do not make the nonlinear time-domain phase flow closed form.
