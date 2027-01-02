# Sealed context-gate evaluation

No candidate was refitted or reselected. All nine arms and seven conditions are retained.

| Arm | id | amplitude | timing | distractor | half_step | quarter_step | eighth_step |
|---|---:|---:|---:|---:|---:|---:|---:|
| hcsn | 1.0419986e-05 | 6.2851043e-05 | 0.00015529111 | 0.0015259256 | 3.6404201e-05 | 7.6587063e-05 | 0.0001201847 |
| financial_polynomial | 1.5612468e-05 | 8.3834011e-05 | 7.4762436e-05 | 0.0018937316 | 3.8322937e-05 | 5.6786905e-05 | 0.00011275413 |
| generic_financial | 0.00044619743 | 0.0012334151 | 0.0020409699 | 0.004330504 | 0.00042933962 | 0.00042737205 | 0.00043211198 |
| generic_polynomial | 0.00060337512 | 0.0016834675 | 0.0025499595 | 0.0048547528 | 0.00056705999 | 0.00057107936 | 0.00058183793 |
| affine_financial | 0.00032963181 | 0.00090978549 | 0.0014693285 | 0.0034255336 | 0.00029723601 | 0.00030586555 | 0.00031887506 |
| affine_polynomial | 0.00048512446 | 0.0015242698 | 0.0020437994 | 0.0041801081 | 0.00044031123 | 0.00043397581 | 0.00043671571 |
| quadratic_financial | 4.6917765e-05 | 0.00018975968 | 0.0001551241 | 0.001741118 | 0.0001190051 | 0.00028170196 | 0.00049994723 |
| quadratic_polynomial | 7.1264417e-05 | 0.00025587375 | 0.00017466363 | 0.0019592738 | 0.00016125681 | 0.00047595377 | 0.00076516221 |
| tanh | 3.0507381e-05 | 0.00015533476 | 0.00018154862 | 0.00084058287 | 2.9925761e-05 | 5.1553606e-05 | 6.9747173e-05 |

Values are mean MSE over six initialization seeds and two shared test populations.
There are 1,512 head rows, not 1,512 independent replications.

## Paired HCSN wins across six seeds

| Control | id | amplitude | timing | distractor | half_step | quarter_step | eighth_step |
|---|---:|---:|---:|---:|---:|---:|---:|
| financial_polynomial | 3/6 | 4/6 | 1/6 | 6/6 | 3/6 | 0/6 | 3/6 |
| generic_financial | 6/6 | 6/6 | 6/6 | 6/6 | 6/6 | 6/6 | 6/6 |
| generic_polynomial | 6/6 | 6/6 | 6/6 | 6/6 | 6/6 | 6/6 | 6/6 |
| affine_financial | 6/6 | 6/6 | 6/6 | 6/6 | 6/6 | 6/6 | 6/6 |
| affine_polynomial | 6/6 | 6/6 | 6/6 | 6/6 | 6/6 | 6/6 | 6/6 |
| quadratic_financial | 6/6 | 6/6 | 3/6 | 6/6 | 6/6 | 6/6 | 6/6 |
| quadratic_polynomial | 6/6 | 6/6 | 2/6 | 6/6 | 6/6 | 6/6 | 6/6 |
| tanh | 5/6 | 6/6 | 5/6 | 0/6 | 2/6 | 1/6 | 1/6 |

These are descriptive paired counts. No multiple-comparison significance claim is made.
