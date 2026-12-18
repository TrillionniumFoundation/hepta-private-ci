"""Independent scalar and Decimal terminal-feature metrics, opened only after sealing."""
from decimal import Decimal
import math

import numpy as np

METHOD_COSTS = {"finish0": 2, "finish1": 4, "finish7": 16,
                "uniform8_euler": 16, "uniform4_heun": 16}


def dec(value):
    return Decimal.from_float(float(value))


def exact_image(generated, target, raw_target, mean, std):
    x, y, target_raw, m, s = [list(map(dec, row)) for row in
                             (generated, target, raw_target, mean, std)]
    raw = [a*b+c for a,b,c in zip(x,s,m,strict=True)]
    mse = sum(((a-b)**2 for a,b in zip(x,y,strict=True)), Decimal(0))/768
    dot = sum((a*b for a,b in zip(raw,target_raw,strict=True)), Decimal(0))
    norm_x = sum((a*a for a in raw), Decimal(0)).sqrt()
    norm_y = sum((a*a for a in target_raw), Decimal(0)).sqrt()
    if norm_x == 0 or norm_y == 0:
        raise ValueError("A zero-norm target cosine cannot be dropped or assigned a fabricated quality")
    cosine = dot/(norm_x*norm_y)
    return mse, max(Decimal(-1), min(Decimal(1), cosine))


def inspect(encoder, generation, identities, measure_module, check, tolerance):
    targets = encoder.arrays("EVALUATION_ONLY_TARGETS.npz")
    needed = {"preprocessed_images", "original_mean", "original_std",
              "raw_clip_features", "standardized_target"}
    if set(targets) != needed:
        raise ValueError("Exact separately collected target members required")
    y, raw_y = targets["standardized_target"], targets["raw_clip_features"]
    mean, std = targets["original_mean"], targets["original_std"]
    for a, shape in ((y,(8,768)),(raw_y,(8,768)),(mean,(1,768)),(std,(1,768))):
        if a.dtype != np.float32 or a.shape != shape or not np.isfinite(a).all():
            raise ValueError("Original finite target/statistics geometry required")
    if not (std > 0).all():
        raise ValueError("Original standard deviations must be positive")
    endpoints = generation.arrays("EVALUATION_ONLY_ENDPOINTS.npz")
    names = [identity+"__"+method for identity in identities for method in METHOD_COSTS]
    if set(endpoints) != set(names):
        raise ValueError("All sixty predeclared endpoints must remain")
    quality, exact_quality, arrays, summaries = {}, {}, {}, []
    for identity in identities:
        quality[identity], exact_quality[identity] = {}, {}
        for method in METHOD_COSTS:
            name = identity+"__"+method
            x = endpoints[name]
            if x.dtype != np.float32 or x.shape != (8,768) or not np.isfinite(x).all():
                raise ValueError("Finite original endpoint geometry required")
            value = measure_module.measure(x, y, raw_y, mean, std)
            mse, cosine = value["standardized_mse"], value["raw_target_cosine"]
            if not value["target_defined"].all() or not np.isfinite(cosine).all():
                raise ValueError("All eight target cosines must be defined")
            if np.any(mse < 0) or np.any(np.abs(cosine)>1+float(tolerance)):
                raise ValueError("A terminal metric is outside its admitted numerical domain")
            exact_utilities = []
            for i in range(8):
                em, ec = exact_image(x[i], y[i], raw_y[i], mean[0], std[0])
                errors = (abs(dec(mse[i])-em)/(1+abs(em)), abs(dec(cosine[i])-ec)/(1+abs(ec)))
                check.add("metric_pair", max(errors)<=tolerance, endpoint=name, image=i,
                          scaled_error=float(max(errors)), mse=float(mse[i]), cosine=float(cosine[i]),
                          exact_mse=str(em), exact_cosine=str(ec))
                exact_utilities.append(Decimal(1)/(1+em)/2+(1+ec)/4)
            q = math.fsum(0.5/(1+float(m))+(1+max(-1.0,min(1.0,float(c))))/4
                          for m,c in zip(mse,cosine,strict=True))/8
            eq = sum(exact_utilities,Decimal(0))/8
            quality[identity][method], exact_quality[identity][method] = q, eq
            error = abs(dec(q)-eq)
            check.add("quality", 0<=q<=1 and error<=tolerance, endpoint=name,
                      absolute_error=float(error), batch_quality=q, exact_batch_quality=str(eq))
            for key in ("standardized_mse","raw_target_cosine","raw_norm","target_defined"):
                arrays[name+"__"+key] = value[key]
            summaries.append({"path_id":identity,"method":method,"batch_quality":q,
                              "exact_batch_quality":str(eq),"metrics":measure_module.summarize(value)})
    return quality, exact_quality, arrays, summaries
