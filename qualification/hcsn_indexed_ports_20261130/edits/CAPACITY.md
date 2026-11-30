# Stronger discriminative and kernel controls

The fixed QDA boundary model can carry at most 7,800 affine coefficients after signs are tied and centering terms are absorbed in biases. A 92-wide joint bank has 7,830 coefficients, and a 120-wide one has 10,210. Width changes require a correspondingly shaped parent, fitted with the same base examples. Each widened candidate receives its own parent's anchor scores. The main deployment comparison with a common parent and equal observed old labels is reported separately.

| QDA meets joint model's 1 pp margin on both old and new accuracy | UCI | MNIST | USPS | Total |
|---|---:|---:|---:|---:|
| Price 64, 200 iterations | 24 | 23 | 22 | 69/72 |
| Price 92, 200 | 18 | 19 | 19 | 56/72 |
| Price 92, 800 | 19 | 19 | 15 | 53/72 |
| Price 120, 800 | 10 | 11 | 12 | 33/72 |
| Rectified 92, 800 | 8 | 8 | 11 | 27/72 |
| Rectified 120, 800 | 6 | 3 | 4 | 13/72 |

At capacity-matched width 92, 800-step price BP achieved new/old accuracies 89.87/86.68% (UCI), 79.90/73.03% (MNIST), 84.99/80.79% (USPS). Rectification at this width produced 90.20/89.82%, 80.91/75.88%, and 85.14/83.00%. All runs reached their numerical iteration cap. The widened rectified encoders retained earlier classes more reliably, while the statistical quadratic criterion classified more incoming images correctly in aggregate. Increasing the step allowance did not consistently improve held-out results.

A conventional degree-two kernel ridge solve gave UCI 93.88/86.42%, MNIST 86.79/68.35%, USPS 89.76/78.95%, with 0.33–0.74 ms median fits. Gaussian kernel ridge yielded 93.99/83.93%, 87.79/63.91%, and 90.01/75.24%. Matched parent anchors and sample counts isolate a tradeoff in how a family allocates changes between incoming and base classes. Plain low-rank Gaussian discriminants are prediction-equivalent to the tested price transport. The evidence supports a bounded no-BP editing option with competitive incoming classification performance, rather than general dominance over discriminative or non-BP alternatives.

The full table includes every preregistered family/checkpoint, new and old endpoints, convergence status, timing and paired comparison. Timing values belong to this shared CPU run. Use CAPACITY_PROTOCOL.md, capacity.py and summarize_deployment.py to reproduce.
