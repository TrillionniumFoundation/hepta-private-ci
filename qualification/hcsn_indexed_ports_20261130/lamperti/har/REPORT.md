# UCI HAR subject-held financial-boundary encoder qualification

The registered comparison used all 30 official participants, retaining every fourth overlapping recording window within participant/activity strata. There were 1,887 training windows from 21 people and 758 test windows from the other nine. Each arm received the same 72 real-valued measurements, the same available labels and a 72-by-6 ridge fit with an intercept. The financial cell used the parent full-contract price table and a two-stage, event-modulated nominal second boundary.

|Encoder|Window accuracy|Balanced accuracy|Macro F1|Subject mean accuracy|
|---|---:|---:|---:|---:|
|Raw statistics|85.49%|85.11%|85.40%|84.84%|
|Constant-variance Brownian|82.32%|81.14%|80.93%|82.15%|
|Financial with fixed second boundary|81.79%|81.18%|81.32%|81.23%|
|Financial with transmitted event probability|81.40%|80.08%|79.88%|81.27%|
|Supervised financial gain adjustment|78.63%|77.97%|78.13%|78.10%|

The frozen financial arm failed its preregistered primary criterion. The window-accuracy differences were −0.92 percentage points against Brownian and −4.09 points against raw. Equal-weight participant differences were −0.89 points (cluster bootstrap interval −1.71 to +0.11) and −3.57 (−9.95 to +2.82). Only nine participants contributed to those intervals. For the financial arm, 0.145% of second-port inputs projected to the wall and none reached the upper clipping limit. Mean first-event probability was 0.223.

Analytic log-gain gradients through both stages and training standardization agreed with independent central differences to 1.27e−8 at initialization. Seven L-BFGS-B iterations and 13 gradient calls changed the two physical gains from (0.025, 0.018) to (0.06638, 0.08067); the put gain reached its registered upper bound. The profiled training objective fell from 0.05658 to 0.04780. Held accuracy fell by 2.77 points. Common raw decoding/preparation took 1.312 s; train-side encoding and direct ridge took 0.0307 s for the frozen financial arm and 0.0296 s for matched Brownian. Gain optimization took a further 1.138 s. These are CPU timings on one run.

Independent full-price adaptive quadrature and SciPy's inverse Gaussian evaluated 24 two-stage outputs, including wall and reset cases; maximum absolute event probability discrepancy from the compiled encoder was 1.88e−7. Results and all subject/held-window predictions, chosen row indices, standardization parameters, frozen heads and selected gains are attached. The source archive is the official UCI repository ID 240. The check consumes the parent Lamperti module and the original full-contract reference pricer.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python har.py UCI_HAR.zip ../price_table.json run
OPENBLAS_NUM_THREADS=1 python scalar_check.py .. /path/to/upstream_pricing_reference.py ../price_table.json run/scalar_check.json
```
