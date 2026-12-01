# Direct learning from censored firing times

We observe stimulus features, time until an event or censoring, and the event bit.
A Brownian process with unit diffusion starts a positive distance u above its
boundary and moves toward the boundary at speed v>0. Its first-passage density is

    f(t;u,v) = u / sqrt(2*pi*t^3) * exp(-(u-v*t)^2/(2*t)).

With an independent exponential observation clock of rate lambda, the event
fraction is p = exp(u*(v - sqrt(v^2+2*lambda))). Conditional on an event before
censoring, T has precisely the same first-passage distribution with unchanged
u and tilted speed w=sqrt(v^2+2*lambda). This follows by normalizing
exp(-lambda*t)*f(t;u,v). The observed event times give the inverse Gaussian
maximum-likelihood estimates for distance (u-hat squared equals the reciprocal of
mean(1/T)-1/mean(T)) and w-hat=u-hat/mean(T). The event fraction then estimates
the original speed through v-hat=w-hat+log(p-hat)/u-hat. This identifies two
continuous physical parameters using observed terminal timing labels and counts.

Per stimulus, use the half-count continuity correction on p and record each
speed floor at 0.03. Write the coefficients of log-distance and log-speed by
event-count-weighted least squares. Rows for old keys do not have a preservation
constraint, so this measures acquisition from scratch. Repeated observations
at each training context, exogenous exponential censoring and known diffusion
units are part of the experiment. The direct estimator uses the same observations
as each gradient method. The pooled full-likelihood fits can also use censored times.

The four fixed seeds each have 256 training keys with 64 or 256 trials per key
and 512 independent test keys with 96 trials each. Eight observed features are
shared by the two structural outputs. The three controls are pooled full-likelihood
L-BFGS with PyTorch reverse-mode differentiation on the exact first-passage model,
the same initialized at the direct estimate, and a Weibull hazard fit. Fit at
float64 on a single T4, randomize method order within paired trial, use independent
warmup data, synchronize CUDA, and include host-to-device transfer in fit time.
The primary endpoint is held-out censored NLL relative to zero-initialized pooled
Wald BP with a predeclared tolerance of 0.001 nats/trial. Record pass counts
at each sample size and all individual results. No selection uses the test set.
The timing claim is restricted to this conditional scalar first-passage head.
