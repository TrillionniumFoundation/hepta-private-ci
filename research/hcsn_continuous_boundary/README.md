# Hepta continuous boundary dynamics

This directory is the stable home for the new HCSN research continuation.
It is based on main `494689d10dde0883f9140b9ed6c42f1c97833fac` and explicitly
reuses the published QVI, full-law temporal network, and fast-age FIFO work
at `a5522589982f1095925d4029b3dc20fbdf97f6a5`. New derivations and experiments
are distinguished from inherited material in their respective reports.

The proposed network communicates a continuous endogenous boundary and
retains the active probability law, deterministic refractory queue, and
typed boundary flux. It is inspired by free-boundary valuation methods;
neither a financial equity value nor a default probability is assumed to be
a ready-made neuron with repeatable spikes.

## Present mathematical increment

- [Finance-to-neuron mapping audit](mathematics/HE_XIONG_MAPPING_AUDIT.zh-CN.md)
  distinguishes what He and Xiong proved from the additional reset/QVI
  construction required here.
- [Full-renewal sensitivity](mathematics/FULL_RENEWAL_SENSITIVITY.md) derives
  a typed Volterra equation and its tangent/adjoint. It includes delayed
  reset births at every later excursion. On the stated positive-gap,
  positive-diffusion, finite-time domain, it proves differentiability of the
  continuous full law and local feedback solution, not merely a first-event
  derivative.
- [Executed moving-boundary qualification](mathematics/MOVING_BOUNDARY_RESULTS.json)
  records spectral comparison, independent finite-volume comparison,
  tangent/adjoint and finite-difference checks, translation symmetry, and
  negative controls that omit reset or birth derivatives.

Run `python mathematics/qualify_moving_boundary.py` with NumPy and SciPy.
The direct Volterra reference is quadratic in the number of time points;
these checks do not establish a training-time speed advantage.

## Repository scope and completion boundaries

[Current-main inventory](audit/CURRENT_MAIN_SUMMARY.json) covers the complete
11,575-entry main tree, including 6,567 Rust and 398 Python files. The audit
uses whole-tree enumeration/search plus focused semantic review of the
neuron, training, artifact, inference and research paths. It does not claim
to have read every line of unrelated or vendored code, or every historical
branch.

The main repository already contains a non-BP PFT candidate contract. The
old `HCSNPD01` phase reader remains a different model family from the new
eight-cell full-law QVI network. Existing contract declarations, mathematical
theorems, numerical checks, real task training, and production activation
are separate completion criteria. No universal advantage over SNNs,
Transformers or multimodal encoders is asserted by the material here.

Further commits add finite-volume derivative analysis, stationary and
dynamic response, actual training/compilation outcomes, and a typed native
inference path. Results, including failures, retain their exact source
identities and stated domains rather than being promoted into a broader
claim of completion.
