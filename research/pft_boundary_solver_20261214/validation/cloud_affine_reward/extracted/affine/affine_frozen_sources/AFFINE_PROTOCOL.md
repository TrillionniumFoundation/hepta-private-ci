# Affine coordinate transport qualification protocol

Frozen before the first execution on 2026-12-14. This is an exact algebra experiment that supplements the existing R17–R19 studies. No language-model checkpoint, new teacher trajectory, network node, user benefit or training speedup is evaluated.

## Question

Can independent cells with *known, valid invertible affine coordinate relations* combine local sufficient statistics, or local quadratic solutions and curvature, into exactly the centralized proximal ridge solution without backpropagation?

The relation is `x_local = L z_canonical`, with augmented bias coordinate 1. The last row of `L` is `[0, ..., 0, 1]`. This is an explicit assumption about actual encoder outputs. Equal vector width, matching hashes, or a fitted map on a small anchor set do not establish this relation globally. Unrelated nonlinear encoders are outside the exact theorem.

## Fixed experiment

- Standard-library `Fraction`; no floating-point inputs to the algebra.
- 24 distinct synthetic objectives: four seeds, three feature dimensions (1/2/3 excluding bias), two precision matrices (feature-only positive regularization with unregularized bias; full SPD precision with cross terms).
- Each objective has 11 observations, two target coordinates and a nonzero prior.
- Each objective is partitioned into 1, 2, 3 and 4 nonempty shards: 96 partition configurations. These are not 96 independent datasets.
- Local feature maps include unequal scales, sign changes, shears, permutations and translations.
- Every merge ordering is checked. Local endpoints are tested with equal prior shares and row-count prior shares, each summing exactly to one.
- Centralized comparison uses independent raw-row Gauss–Jordan equations; the candidate uses exact LDL^T. Direct raw-row stationarity is independently checked.
- Four explicit counterexamples: retaining an isotropic local prior after a nonorthogonal feature change; ordinary averaging of local weights; counting the global prior once per shard; nonlinear features that erase input sign.
- Contract controls reject duplicate sample identities, stale parent, different canonical features/target units/action identity, different priors/precisions, invalid prior total, floating-point/bool inputs, singular maps, incorrect affine bias row and indefinite precision.
- Four deliberate feature-relation errors check the exact perturbation identity and an induced-infinity-norm error budget. Knowing this error requires separate evidence; the experiment does not supply it for real encoders.

## Execution and records

Run `python3 -B qualify_affine_transport.py --output NEW_PATH.json`. Outputs are create-only. The result contains code hashes, exact rational results, check denominators, Python/platform identity, CPU and wall duration. Duration is qualification-program cost only.

Small local verification may be used while the root agent checks the preferred HeptaRuntime Colab/Kaggle route. Any cloud rerun must preserve both original source files and report its own environment separately. This protocol authorizes no production installation, consensus update, workflow publication or merging of protected branches.

## Interpretation

Zero exact error closes the finite prototype's algebraic implementation checks. The general statement is proved separately. Production still needs independently justified feature maps, semantic/source provenance, a bounded numerical representation, actual training/holdout quality, communication/custody accounting and the existing owner adoption path. Exact duplicate-ID checking does not detect the same observation assigned two different IDs.
