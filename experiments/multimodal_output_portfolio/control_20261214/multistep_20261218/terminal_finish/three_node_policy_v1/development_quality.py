"""Training-only scalar terminal quality from already independently checked old arrays."""
import math

import numpy as np


def quality(archive, prefix):
    mse = archive[prefix + "__standardized_mse"]
    cosine = archive[prefix + "__raw_target_cosine"]
    defined = archive[prefix + "__target_defined"]
    if any(a.shape != (8,) for a in (mse, cosine, defined)):
        raise ValueError("Eight per-image quality records required")
    if (not defined.all() or not np.isfinite(mse).all() or not np.isfinite(cosine).all()
            or np.any(mse < 0) or np.any(np.abs(cosine) > 1 + 2e-12)):
        raise ValueError("Undefined or invalid quality cannot be silently excluded")
    bounded = [max(-1.0, min(1.0, float(v))) for v in cosine]
    per_image = [0.5 / (1.0 + float(m)) + 0.25 * (1.0 + c)
                 for m, c in zip(mse, bounded, strict=True)]
    q = math.fsum(per_image) / 8
    return q, {"mse": mse.tolist(), "raw_cosine": cosine.tolist(),
               "bounded_cosine": bounded, "per_image_quality": per_image,
               "batch_quality": q, "alpha": 0.5}
