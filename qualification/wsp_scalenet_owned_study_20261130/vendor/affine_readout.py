"""Train-feature-only affine readout candidates; no model calls or gradients."""
import numpy as np


def inputs(features, centers, heads):
    if any(np.asarray(x).dtype != np.dtype("<f4") for x in [*features, centers, heads]):
        raise ValueError("original float32 words required")
    z = [np.array(x, dtype=np.float64, copy=True) for x in features]
    c = np.array(centers, dtype=np.float64, copy=True)
    a = np.array(heads, dtype=np.float64, copy=True)
    if len(z) != 3 or any(x.ndim != 2 for x in z):
        raise ValueError("three paired feature matrices")
    n, d = z[0].shape
    if n < 2 or any(x.shape != (n, d) for x in z):
        raise ValueError("equal paired train rows and feature width")
    if a.ndim != 3 or a.shape[0] != 3 or a.shape[2] != d or c.shape != (3, d):
        raise ValueError("centers[3,d] and row-oriented heads[3,k,d]")
    if not 1 <= a.shape[1] <= min(d, n - 1):
        raise ValueError("bounded output rank")
    if any(not np.isfinite(x).all() for x in [*z, c, a]):
        raise ValueError("finite feature and original parameter words")
    return z, c, a


def cca(features, output_width):
    """The frozen ridge-whiten/concatenate/top-eigenspace recipe, in float64."""
    n = len(features[0])
    means = np.stack([x.mean(axis=0) for x in features])
    centered = [x - m for x, m in zip(features, means)]
    whiteners, ridges = [], []
    for x in centered:
        eig, vec = np.linalg.eigh(x.T @ x / n)
        ridge = max(1e-8, 0.1 * float(eig.mean()))
        whiteners.append((vec * (np.maximum(eig, 0) + ridge) ** -0.5) @ vec.T)
        ridges.append(ridge)
    joined = np.concatenate([x @ w for x, w in zip(centered, whiteners)], axis=1)
    eig, vec = np.linalg.eigh(joined.T @ joined / n)
    blocks = np.split(vec[:, -output_width:], 3)
    heads = np.stack([(w @ block).T for w, block in zip(whiteners, blocks)])
    if not np.isfinite(heads).all():
        raise ValueError("nonfinite spectral candidate")
    return means, heads, dict(ridges=ridges, top_eigenvalues=eig[-output_width:].tolist(),
                             feature_rows=n, covariance_eigendecompositions=4)


def minimum_center(original, target_mean, head):
    """Minimum Euclidean center move within the numerically retained row space."""
    _, singular, vh = np.linalg.svd(head, full_matrices=False)
    tolerance = np.finfo(np.float64).eps * max(head.shape) * singular[0]
    basis = vh[singular > tolerance]
    delta = ((target_mean - original) @ basis.T) @ basis
    result = original + delta
    residual = head @ (result - target_mean)
    return result, dict(rank=len(basis), singular_tolerance=float(tolerance),
                        bias_residual_max=float(np.max(np.abs(residual))),
                        center_delta_norm=float(np.linalg.norm(delta)),
                        full_center_delta_norm=float(np.linalg.norm(target_mean - original)))


def align_heads(original, proposed):
    """One common orthogonal output rotation minimizes squared head-word distance."""
    cross = sum(old @ new.T for old, new in zip(original, proposed))
    u, singular, vh = np.linalg.svd(cross, full_matrices=False)
    rotation = u @ vh
    aligned = np.stack([rotation @ a for a in proposed])
    return aligned, dict(orthogonality_error=float(np.linalg.norm(rotation.T @ rotation -
                           np.eye(rotation.shape[0]))),
                         raw_delta_norm=float(np.linalg.norm(proposed - original)),
                         aligned_delta_norm=float(np.linalg.norm(aligned - original)),
                         cross_singular_values=singular.tolist())


def stored(centers, heads):
    c, a = np.asarray(centers, dtype="<f4"), np.asarray(heads, dtype="<f4")
    if not np.isfinite(c).all() or not np.isfinite(a).all():
        raise ValueError("float32 candidate overflow")
    return dict(centers=c.copy(), heads=a.copy())


def candidates(features, centers, heads):
    """No DEV/held inputs, selection, optimizer, forward callback or mutation."""
    z, old_c, old_a = inputs(features, centers, heads)
    means, new_a, fit = cca(z, old_a.shape[1])
    bank = dict(KEEP=stored(old_c, old_a), CENTER=stored(means, old_a),
                HEAD=stored(old_c, new_a), JOINT=stored(means, new_a))
    aligned, alignment = align_heads(old_a, new_a)
    minimum = [minimum_center(c, m, a) for c, m, a in zip(old_c, means, aligned)]
    bank["JOINT_MINIMUM_GAUGE"] = stored(np.stack([x[0] for x in minimum]), aligned)
    for seed in (0, 1, 2):
        rng = np.random.default_rng(seed)
        shuffled = [z[0], z[1][rng.permutation(len(z[0]))],
                    z[2][rng.permutation(len(z[0]))]]
        shuffle_c, shuffle_a, _ = cca(shuffled, old_a.shape[1])
        bank["SHUFFLE_" + str(seed)] = stored(shuffle_c, shuffle_a)
        changes = []
        for original, proposed in ((old_c, means), (old_a, new_a)):
            noise = rng.standard_normal(original.shape)
            for view in range(3):
                norm = np.linalg.norm(noise[view])
                noise[view] *= np.linalg.norm(proposed[view] - original[view]) / norm
            changes.append(original + noise)
        bank["RANDOM_" + str(seed)] = stored(*changes)
    metadata = dict(primary_fit=fit, common_rotation=alignment,
                    minimum_centers=[x[1] for x in minimum],
                    mathematical_gauge_theorem_available=True,
                    numerical_projector_exactness_claimed=False,
                    candidate_cca_fits=4, total_covariance_eigendecompositions=16,
                    stored_float32_equivalence_claimed=False,
                    models_evaluated=0, gradients=0, optimizer_updates=0,
                    quality_or_NDU_improvement_proven=False)
    metadata["deltas"] = {
        name: dict(center_norm=float(np.linalg.norm(x["centers"].astype(float) - old_c)),
                   head_norm=float(np.linalg.norm(x["heads"].astype(float) - old_a)),
                   changed_center_words=int(np.count_nonzero(x["centers"].view("<u4") != old_c.astype("<f4").view("<u4"))),
                   changed_head_words=int(np.count_nonzero(x["heads"].view("<u4") != old_a.astype("<f4").view("<u4"))))
        for name, x in bank.items()}
    return bank, metadata


def embeddings(features, candidate):
    """Readout-only replay; caller must count every row and authenticate its cache."""
    result = []
    for x, c, a in zip(features, candidate["centers"], candidate["heads"]):
        raw = (np.asarray(x, dtype=np.float32) - c) @ a.T
        result.append(raw / np.maximum(np.linalg.norm(raw, axis=1, keepdims=True), 1e-7))
    return result
