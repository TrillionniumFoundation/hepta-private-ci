# Fixed-budget follow-up

After observing the four original cohorts, freeze four new cohort seeds
33149, 61559, 61909 and 98791. They are reserved for this follow-up. Each
allocation uses exactly 65,536 terminal observations, with repetitions per key
16, 64, 256 or 1,024. Use the same withheld 512 keys, 96 trials per key for all
allocations in a seed. Fit the direct moment update, a single analytical Fisher
scoring step initialized at the direct fit, and the full pooled likelihood by
L-BFGS with the exact analytic score. The scoring step consumes all terminal
and censoring times; it uses first derivatives of the chosen statistical family.
Its numerical score and weighting matrix are local to the 16 parameters in this
block. Straight-line closed-form editing pertains only to the direct method.
Use a half-count correction and a speed floor of 0.03, as in the GPU protocol.
Predeclare the same absolute tolerance 0.001 nats per test trial, recording every
result. Data generation and evaluation clocks are outside the training clock.
