# Independent review and non-threshold erratum

The parent reviewer independently checked the protocol before numerical
qualification. The original v1 protocol and profile thresholds remain frozen.

The RMS local calculation must include epsilon quantization: mean-square
arithmetic plus epsilon contributes less than 2.5q, rather than 2q. A safe local
square-root error is 14q. With normalized magnitude <=8.001 and denominator
>=.124, the resulting local normalized error is below 905q, still covered by
the preregistered 1024q. No acceptance threshold changes.

The call derivative has a stronger independently derived bound
1932661/1202364 < 1.608 < 6; put derivative <=3/e <3 and hit derivative <=3/4 <1.
For the exact renewal, g<=(1-db)/4 and dt>=1/20 imply
||A||_infinity <= max(323/332,40/41)=40/41 <122/125 <.98.
The continuous vector field points inward on every face of the b/ready unit
square, with equilibrium in [1/3,1]. Therefore its exact flow preserves that
square, and projection in the declared Q40 profile is nonexpansive relative to
the real reference. These observations support the existing error recurrence.

Resource sequencing: the real HeptaRuntime cloud route is being recovered from
its installed Mac executable. The parent authorized an immediate ROG native
diagnostic to expose implementation defects, followed by preferential actual
Colab/Kaggle reproduction. An operator-host run must not be labeled cloud.

The independent exact-Fraction recurrence review is recorded separately in
`continuation_r2_f8053/verify_event_bounds.py` and `EVENT_BOUND_REVIEW.json`.
Across 672 quantities, 488 binary-floating recurrence values are slightly below
their exact rational counterparts; the largest difference is about 2.29e-18.
Therefore the v1 executable acceptance budget is a floating approximation, not
itself a rigorously rounded outer enclosure. Its frozen acceptance numbers stay
unchanged. The separately upward-rounded theoretical seven-head bound at 16
events is 304682933/Q = 0.0002771075132841361. The exact local RMS bound is
(28031/31)q <905q <1024q. Observed acceptance is far inside both boundaries;
this is not a reason to erase the distinction or revise the original threshold.
