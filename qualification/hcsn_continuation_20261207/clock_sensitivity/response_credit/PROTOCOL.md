# Response eligibility and profiled credit: zero-update TRAIN/VAL diagnosis

Aligned heads and fresh outcomes are immutable at
2930049a3277f107920ada87a964960fe46cfc35. HCSN's relative readout improvement
passed the declared seed-averaged gate, while ordinary linear remained more
accurate and much cheaper. This diagnostic asks whether the existing recurrent
gain direction contains a useful residual mode after the response contract and
readout objective have been corrected. It is not another theta search.

Use only the original TRAIN/VAL first 64 episodes and selected aligned heads.
Do not access a fresh check population. All three backends retain theta=1,
104 head coefficients and the same fixed metric, scale, ridge and mesh penalty.
There are zero new head fits and zero state updates.

## Target-free forward differentiation and independent credit

For nonlinear backends, both the real and matched-marker zero-payload states
depend on theta: E_response = E_real - E_reference. Treating the null branch
as constant is incorrect. Their slow payload-value features have zero theta
derivative. Ordinary affine response uses the proved single-state recurrence
and differentiates it with the existing linear_step eligibility implementation;
bias/threshold/initial state are zero and recurrence normalization stays fixed.

At theta=1 encode TRAIN/VAL features and eligibility. TRAIN-only theta+/-1e-4
forwards (dtheta=0) serve solely as central-difference validation, not candidate
selection. There are 40 actual checkpoint encoders: 16 for each nonlinear
backend and 8 for ordinary single-state. Record every call and its cost.
Theta=1 features must agree with the original aligned-training arrays within
1e-12. Analytic feature derivative must have <=2e-5 relative central-difference
error, or <=1e-10 absolute. Objective derivative must have <=2e-4 relative error,
or <=1e-7 absolute. Preserve failures without choosing another epsilon.

Construct the same augmented A and Y as the real aligned fit, including the
fixed principal covariance ridge factor and mesh rows. A' has zero ridge rows,
standardized response eligibility in data rows, and eligibility differences in
mesh rows. At the unchanged aligned W and r=AW-Y, compute

    (A^T A) W' = -A'^T r - A^T A' W,
    r' = A'W + AW',
    g = 2<r,A'W>/4,
    H_GN = 2||r'||^2/4.

Use QR and triangular solves, no inverse. Record actual head stationarity,
linear solve residual, envelope/full-gradient cancellation and condition number.
The old head is not reoptimized here; W' is its implicit optimum derivative.
Central differences of the fixed-W objective verify g because the existing
optimum satisfies stationarity. H_GN is approximate curvature, not global safety.

On VAL, include both eligibility and trained-head motion when computing the
profiled prediction derivative. Report each world's derivative of VAL NMSE;
this remains a development diagnostic using labeled VAL, not fresh improvement.

## Local information and interpretation

Project standardized TRAIN eligibility onto the current 26-feature TRAIN span
using SVD with relative rank threshold 1e-10. Report rank, singular values,
novel-eligibility norm fraction, prediction-residual alignment and the
unregularized projection residual. This diagnoses a local parameter direction,
not global reachability, impossibility, or biological advantage.

A small or conflicting direction does not justify blindly increasing R search.
A useful local direction still needs actual constrained learning and a separately
sealed fresh test before claiming utility. Preserve all ordinary comparisons,
both worlds, raw costs and original failures. No old UNKNOWN confirmation is
duplicated and no six-seed gate is completed.
