# All 24 candidates, unchanged original outcomes

Ratio = learned future MSE / its own frozen decoder MSE. Both dt resolutions are retained as a range; every candidate failed the frozen practical joint gate. This table is descriptive, without selection.

| Continuation | Model seed | Backend | Readout rule | Accepted / 512 | Linear MSE ratio, dt range | Nonlinear MSE ratio, dt range | Largest old-validation MSE ratio |
|---|---:|---|---|---:|---:|---:|---:|
| 920811 | 860201 | hcsn | full_nlms | 32 | 1.015571–1.015573 | 0.965410–0.965413 | 1.053559 |
| 920811 | 860201 | hcsn | fixed_projection | 32 | 1.013233–1.013235 | 0.968129–0.968132 | 1.054170 |
| 920811 | 860201 | hcsn | oja_projection | 32 | 1.009079–1.009080 | 0.967661–0.967665 | 1.023709 |
| 920811 | 860201 | ordinary_linear | full_nlms | 60 | 1.006862–1.008410 | 0.981312–0.983617 | 1.041141 |
| 920811 | 860201 | ordinary_linear | fixed_projection | 56 | 1.006690–1.008167 | 0.980850–0.983194 | 1.047729 |
| 920811 | 860201 | ordinary_linear | oja_projection | 56 | 1.006690–1.008167 | 0.980850–0.983194 | 1.047732 |
| 920811 | 860203 | hcsn | full_nlms | 31 | 0.977463–0.977466 | 1.038625–1.038629 | 1.042167 |
| 920811 | 860203 | hcsn | fixed_projection | 30 | 0.977393–0.977396 | 1.035523–1.035527 | 1.043236 |
| 920811 | 860203 | hcsn | oja_projection | 30 | 0.977396–0.977399 | 1.035520–1.035524 | 1.043231 |
| 920811 | 860203 | ordinary_linear | full_nlms | 52 | 0.992925–0.995989 | 0.996060–0.997759 | 1.045435 |
| 920811 | 860203 | ordinary_linear | fixed_projection | 52 | 0.991451–0.994787 | 0.988453–0.989730 | 1.049331 |
| 920811 | 860203 | ordinary_linear | oja_projection | 52 | 0.991451–0.994787 | 0.988453–0.989730 | 1.049329 |
| 920813 | 860201 | hcsn | full_nlms | 74 | 1.002297–1.002300 | 1.026129–1.026131 | 1.061980 |
| 920813 | 860201 | hcsn | fixed_projection | 65 | 1.008209–1.008211 | 1.029222–1.029224 | 1.060215 |
| 920813 | 860201 | hcsn | oja_projection | 65 | 1.008211–1.008213 | 1.029234–1.029236 | 1.060209 |
| 920813 | 860201 | ordinary_linear | full_nlms | 76 | 0.987291–0.988191 | 1.003401–1.006299 | 1.087261 |
| 920813 | 860201 | ordinary_linear | fixed_projection | 76 | 0.987292–0.988193 | 1.003403–1.006301 | 1.087279 |
| 920813 | 860201 | ordinary_linear | oja_projection | 76 | 0.987292–0.988193 | 1.003403–1.006301 | 1.087282 |
| 920813 | 860203 | hcsn | full_nlms | 82 | 0.984148–0.984150 | 0.987439–0.987444 | 1.087185 |
| 920813 | 860203 | hcsn | fixed_projection | 82 | 0.984268–0.984270 | 0.987491–0.987497 | 1.087321 |
| 920813 | 860203 | hcsn | oja_projection | 82 | 0.984264–0.984266 | 0.987493–0.987499 | 1.087329 |
| 920813 | 860203 | ordinary_linear | full_nlms | 87 | 0.994196–0.995308 | 0.941354–0.941934 | 1.070629 |
| 920813 | 860203 | ordinary_linear | fixed_projection | 87 | 0.994194–0.995306 | 0.941352–0.941933 | 1.070630 |
| 920813 | 860203 | ordinary_linear | oja_projection | 87 | 0.994194–0.995306 | 0.941352–0.941933 | 1.070631 |
