"""Finite, read-only numerical provenance for an existing authored provider."""

import argparse
import hashlib
import importlib
import json
import math
from pathlib import Path
import platform
import sys

import numpy as np


def describe_array(array, digest):
    a = np.asarray(array)
    result = dict(shape=list(a.shape), dtype=a.dtype.str, digest=digest(a), values=a.tolist())
    if a.dtype.kind == "f":
        result["hex_values"] = [float(v).hex() for v in a.reshape(-1)]
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--provider-sha", required=True)
    args = parser.parse_args()
    sys.path.insert(0,str(Path(args.repo).resolve()))
    p = importlib.import_module("tools.hcsn.direct_programmed_stem_20261227.r2.provider")
    provider_hash = hashlib.sha256(Path(p.__file__).read_bytes()).hexdigest()
    if provider_hash != args.provider_sha:
        raise ValueError("provider source differs from the requested diagnostic revision")
    fc, dynamics, knowledge = p.fc, p.dynamics, p.knowledge
    bank = knowledge.build_default_bank()
    skill = p.skill_for_bank(bank,1)
    seed = fc.make_seed()
    cpu_features = getattr(np._core._multiarray_umath,"__cpu_features__",{})
    result = dict(schema="hepta.hcsn.numeric-portability-diagnostic.v1", label=args.label,
        diagnostic_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        environment=dict(python=platform.python_version(), numpy=np.__version__,
                         machine=platform.machine(), byte_order=sys.byteorder,
                         simd_enabled=sorted(k for k,v in cpu_features.items() if v)),
        source_contract=p.source_contract(), model_identity=p.bundle_identity(bank,skill),
        bank_identity=bank.model_identity, bank_snapshot=bank.snapshot(),
        skill_model_digest=skill.model_digest, skill_protected_digest=skill.protected_digest,
        generation_digest=fc.generation_digest(skill.generation),
        tables={k:describe_array(v,fc.tensor_digest) for k,v in fc.numeric_tables(skill.generation).items()},
        seed_tables={k:describe_array(v,fc.tensor_digest) for k,v in fc.numeric_tables(seed).items()},
        event_weights=describe_array(skill.event_weights,fc.tensor_digest),
        prediction_weights=describe_array(skill.prediction_weights,fc.tensor_digest),
        profile_costs=[])
    coeff = bank.coefficients("execution_cost")
    for profile in p.CONTRACT["action_profiles"]:
        duration,power,resource = (profile[k] for k in ("duration","power","resource"))
        t = bank.quantity(duration,"second")
        energy = bank.apply("energy",bank.quantity(power,"watt"),t)
        inputs = [1.,t.si_value,energy.si_value,bank.quantity(resource,"resource").si_value]
        products = [float(a)*float(b) for a,b in zip(coeff,inputs)]
        observed = p.observed_cost(bank,duration,power,resource)
        result["profile_costs"].append(dict(profile=profile, observed=observed, observed_hex=observed.hex(),
             energy=energy.si_value, energy_hex=energy.si_value.hex(),
             coefficient_hex=[float(v).hex() for v in coeff], input_hex=[float(v).hex() for v in inputs],
             product_hex=[v.hex() for v in products],
             ordinary_sum_hex=sum(products).hex(), accurate_sum_hex=math.fsum(products).hex(),
             numpy_dot_hex=float(np.dot(coeff,np.array(inputs))).hex()))
    raw=json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n"
    if len(raw.encode()) > 131072:
        raise ValueError("diagnostic exceeded its finite output bound")
    destination=Path(args.out)
    destination.parent.mkdir(parents=True,exist_ok=True)
    with destination.open("x") as output:
        output.write(raw)
    print(json.dumps(dict(label=args.label,path=str(destination),bytes=len(raw.encode()),
                          sha256=hashlib.sha256(raw.encode()).hexdigest(),
                          model_identity=result["model_identity"],
                          profile_costs=[x["observed_hex"] for x in result["profile_costs"]])))


if __name__ == "__main__":
    main()
