from fractions import Fraction
import gzip
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import zipfile

import numpy as np
from reference_data import load_module, load_reference, pinned
from search import identity, load_directions
from evaluate import load_candidates


def resolve_inputs(path):
    descriptor = json.loads(path.read_bytes())
    return {name: (path.parent / value).resolve() for name, value in descriptor.items()}


def prepare(descriptor, protocol, output, save):
    ray_root = Path(__file__).resolve().parent.parent / "ndu_ray_search"
    direct_protocol = json.loads((ray_root / "PROTOCOL.json").read_bytes())
    adam_protocol = json.loads((ray_root / "MATCHED_ADAM_PROTOCOL.json").read_bytes())
    reference = load_reference(descriptor["reference"], direct_protocol)
    assert reference["eta"] == Fraction(protocol["risk_threshold"])
    parameters, provenance = {}, {}
    raw_protocol = dict(direct_protocol, directions=protocol["parameter_family"]["raw_endpoints"])
    for name, values in load_directions(descriptor["fit"], raw_protocol).items():
        parameters[name + "__endpoint"] = values
    for source, settings in (("direct_search", direct_protocol), ("adam_search", adam_protocol)):
        options = SimpleNamespace(search=descriptor[source], fit=descriptor["fit"])
        frozen, candidates, _ = load_candidates(options, settings)
        for direction in settings["directions"]:
            parameters[direction + "__ray"] = candidates[direction + "__maximum_NDU"]
        provenance[source] = identity((descriptor[source] / "FROZEN_PARAMETERS.private.json").read_bytes())
    assert len(parameters) == 12
    radius = Fraction(protocol["radius"])
    family = {"parameters": {}, "sources": provenance, "candidate_reselection_permitted": False,
              "entropy_acquired": False, "base_model": protocol["base_model"], "history": protocol["historical_signatures"]}
    for name, values in parameters.items():
        content = values.astype("<f8").tobytes()
        assert len(content) == 1272 and np.isfinite(values).all()
        assert sum((Fraction(float(value)) ** 2 for value in values.ravel()), Fraction()) <= radius ** 2
        entry = save(output / "parameters" / (name + ".f64le"), content, binary=True)
        family["parameters"][name] = entry
    family_pin = save(output / "FAMILY_BEFORE_ENTROPY.json", family)
    history = pinned(descriptor["history"], protocol["historical_signatures"])
    known = frozenset(history[position:position + 32] for position in range(0, len(history), 32))
    assert len(known) == protocol["historical_signatures"]["count"]
    save(output / "HISTORY_FROZEN.sha256.bin", history, binary=True)
    model = json.loads(gzip.decompress(pinned(descriptor["model"], protocol["base_model"])))
    material = descriptor["materials"]
    pinned(material / "fresh_interfaces_4304.py", protocol["source_interface"])
    pinned(material / "source_closure" / "SOURCE_IDENTITY.json", protocol["original_source_identity"])
    wrapper = load_module(material / "fresh_interfaces_4304.py", "fresh_ray_original_interfaces")
    interfaces = wrapper.load_interfaces(np, material / "source_closure")
    support_bounds = {}
    for domain_name in protocol["domains"]:
        domain = interfaces.ctx.protocol["train_domain" if domain_name == "iid" else "ood_domain"]
        upper = (3 * Fraction(float(max(domain["prices"]))) + 6 * Fraction(float(domain["repair_price"]))
                 + 6 * Fraction(float(domain["latency_price"])) * Fraction(float(max(domain["durations"]))))
        rounding_allowance = Fraction(1, 1 << 40)
        assert upper + rounding_allowance < 2
        support_bounds[domain_name] = {"fee_bound_before_rounding": str(upper), "rounding_allowance": str(rounding_allowance),
                                      "loose_total_fee_upper": 2, "payoff_range": [-3, 1], "calls_range": [1, 7]}
    save(output / "GENERATOR_SUPPORT_BOUND.json", {"domains": support_bounds,
         "source": protocol["original_source_identity"], "maximum_ticks": 6, "maximum_reads": 3,
         "repair_bound": "Allow one repair on every tick; this enlarges the legal support",
         "rounding_bound": "At most 24 nonnegative fee operations/differences of magnitude below 2; binary64 absolute error is covered by 2^-40",
         "inference_target": "Pooled equal IID/OOD mixture only; domain-specific results are descriptive"})
    pinned(descriptor["qualification_helper"], protocol["qualification_helper"])
    qualification_helper = load_module(descriptor["qualification_helper"], "fresh_ray_qualification")
    with zipfile.ZipFile(descriptor["qualification_archive"]) as archive:
        content = archive.read("qualification.json.gz")
    assert identity(content) == protocol["qualification_fixture"]
    fixture = json.loads(gzip.decompress(content))
    qualification = qualification_helper.full_feature_qualification(interfaces, model, fixture["cases"], fixture["array_pins"], np)
    assert qualification["completed"] is True and qualification["states"] == 76984
    qualification_pin = save(output / "ORIGINAL_ACTOR_QUALIFICATION.json", qualification)
    return reference, parameters, model, known, interfaces, wrapper, family_pin, qualification_pin
