# Qualification correction and complete construction cost

The first synthetic qualification is retained under original_qualification_v1. It passed for the declared default gamma=1 and power-of-two substep counts. Its original source and report identities remain intact.

Independent review identified two general-interface/documentation issues:

1. The rational matrix helper rounded epsilon*gamma and dt/M before converting to Fraction. The corrected helper multiplies and divides exact rational representations of the original parameters. It still requires the exact equality kappa=epsilon*gamma for this reference family's P-norm identity. General mathematical static capacity only needs nonzero gain; the present constructor implements this narrower qualified parameter family.
2. Sorting and raw weight generation cost O(nd+n log n+nq) scalar operations, but the implemented all-pair separation validation performs n(n-1) exact dot products. The complete current constructor costs O(n^2 d+nq+n log n), excluding rational bit complexity and physics setup. The old report's lower complexity metadata is superseded by this accounting. Subsequent head edits cost O(nq).

The revised finite qualification adds non-power-of-two substep counts M=3 and M=5, retaining M=1,2,4 and all gain checks. The original default cases and the eight-anchor construction are compared against the saved original arrays; any difference is reported rather than hidden. The constructor's numerical model and the selected anchors are unchanged.

The observed binary64 trajectory remains a numerical evaluation of the real-arithmetic discrete map. Exact rational gain/separation calculations do not provide an interval proof of every floating-point field or network operation.
