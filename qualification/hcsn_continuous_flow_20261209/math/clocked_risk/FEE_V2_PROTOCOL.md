# Signed primitive correction

The first fee run terminated during evaluation of the incomplete gamma primitive at a negative upper limit. Retain its source, manifest, failed status, original raw digest and a concise error record in FEE_FAILURE.json. A local raw traceback is not required for replay. Replace that real signed primitive by u^(j+1) * hyp1f1(j+1,j+2,-lambda*u)/(j+1), analytic on both sides of zero. Retain the same original tests, displacements, precision, sampled controls and error thresholds. This changes no mathematical rule or coefficient.

