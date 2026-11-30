# Depth stress on the reversible event cell

Depth D repeats the same financial 4-component transform at each of 18 ports. The physical margin input at depth zero already includes train normalization, clipping and logistic scaling. Its independent ridge accuracy of 86.68% is measured on that coordinate system, compared with 85.49% in the primary original raw-stat coordinate system. Each row below uses the same 1,887 training and 758 official held-participant windows, an identical ridge specification and a separately fitted head. The Jacobians are of the full path from physical input margins to terminal transmitted margins. The local directional-derivative check had maximum absolute discrepancy 2.20e−9.

|Depth|Pure median σmin|Pure accuracy|0.1 event residual median σmin|Residual accuracy|1/(30D) residual median σmin|Scaled residual accuracy|
|---:|---:|---:|---:|---:|---:|---:|
|0|1|86.68%|1|86.68%|1|86.68%|
|1|0.1582|83.11%|0.8236|87.20%|0.9410|86.68%|
|2|0.1599|81.40%|0.6754|87.86%|0.9417|86.68%|
|4|0.03064|81.13%|0.4493|87.73%|0.9420|86.68%|
|8|0.003036|78.76%|0.1928|87.73%|0.9422|86.68%|
|16|0.00003125|79.68%|0.03424|87.99%|0.9423|86.68%|
|32|7.45e−9|76.91%|0.001089|86.02%|0.9423|86.68%|

At depth 32, all 758 pure event output vectors remained distinct after terminal FP32 rounding and 757 remained distinct after terminal BF16 rounding. Nevertheless, the least full-Jacobian singular value across held ports was 4.31e−12 and the median least singular value fell far below the preregistered 1e−4 threshold. Unique output count alone would miss this failure. Both residual arms met the two registered criteria. Fitting the final classifier was direct. These measurements characterize an input/state derivative, and give no end-to-end task gradient with respect to shared physical parameters.

For a conservative proof, let T(x)=.04+.72·packet(x). For T, the first-event tail derivative in Lamperti distance is bounded by 2/sqrt(2π·.8), and every second-event derivative in total transformed distance by 2/sqrt(2π·.5). Both coordinate gradients are at most 1/.22. Under c=.92+.08p on [.04,.76]^4, the absolute row sum of the relative second margin Jacobian is at most 1/.92+1.76(.08/.22)(2/sqrt(2π·.8))/.92². Thus ||DT||∞ is at most .72(2/sqrt(2π·.5))/.22 times that quantity, below 6.6. In four dimensions ||DT||2≤2||DT||∞<13.2. With λ=1/(30D), a Jacobian of R=(1−λ)x+λT differs from identity in spectral norm by at most 14.2/(30D)<.5/D. Submultiplicativity of the largest singular value and supermultiplicativity of the smallest bound all products at depth D by (1−.5/D)^D≥.5 and (1+.5/D)^D≤exp(.5). The usual almost-everywhere interpretation applies to the interpolated numerical coordinate; the source analytic physical model is smooth on the active compact domain. The cube maps into itself.

The depth-scaled arm's depth-32 singular range over all 13,644 held groups was [.92984,.99128], while mean absolute distance from its initial 72-dimensional representation was only .00920. A conservative bypass stabilizes derivatives at the cost of restricting representation change. This stress test involved tied frozen weights and one sensor task and has no independent task-quality superiority criterion. Seed selection, roofline throughput, deep optimization and cross-modal transfer are outside this measured experiment.
