"""Independent old-input decoding; no imports from the fitting source directory."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import zipfile

import numpy as np

import direct_oracle as oracle


def read(core):
    spec = json.loads((Path(core) / "OLD_DATA.json").read_text())
    payload = {key: Path(row["path"]).read_bytes() for key, row in spec["files"].items()}
    if any(hashlib.sha256(payload[key]).hexdigest() != row["sha256"]
           for key, row in spec["files"].items()):
        raise ValueError("An original data file differs from its registered identity")
    observations, qualities = {}, {}
    with np.load(BytesIO(payload["inputs"]), allow_pickle=False) as inputs, \
            np.load(BytesIO(payload["noises"]), allow_pickle=False) as noises, \
            np.load(BytesIO(payload["finish_outputs"]), allow_pickle=False) as finishes, \
            zipfile.ZipFile(BytesIO(payload["prefix_zip"])) as prefixes:
        reference = json.loads(prefixes.read("results/RESULT.json"))
        if [row["key"] for row in reference["cases"]] != spec["cohort_order"]:
            raise ValueError("The complete fixed cohort order differs")
        for case in reference["cases"]:
            key = case["key"]
            seed, posterior = key.split("_")[:2]
            context = inputs[seed + "__" + posterior + "__context"].copy()
            if "_matched_" not in key:
                context = np.concatenate((context[1:], context[:1]), axis=0)
            noise = noises[seed + "__flow_noise"].copy()
            states = {0: noise.copy()}
            for step in (1, 7):
                row = next(x for x in case["checkpoints"] if x["step"] == step)
                packed = prefixes.read("results/" + row["file"])
                if hashlib.sha256(packed).hexdigest() != row["sha256"]:
                    raise ValueError("A fixed prefix container differs")
                with np.load(BytesIO(packed), allow_pickle=False) as archive:
                    states[step] = archive["state"].copy()
                if hashlib.sha256(states[step].tobytes()).hexdigest() != row["state_sha256"]:
                    raise ValueError("A fixed accepted prefix differs")
            observations[key] = {"states": states, "context": context, "noise": noise,
                                 "statistics": {k: oracle.stats(v, context, noise)
                                                for k, v in states.items()}}
            qualities[key] = {}
            for step in (0, 1, 7):
                prefix = key + "__finish" + str(step)
                mse, cosine = finishes[prefix + "__standardized_mse"], finishes[prefix + "__raw_target_cosine"]
                defined = finishes[prefix + "__target_defined"]
                if mse.shape != (8,) or cosine.shape != (8,) or not defined.all():
                    raise ValueError("Whole-batch terminal labels are required")
                qualities[key][step] = oracle.quality(mse, cosine)
    return observations, qualities, spec
