"""Read only the six hash-bound old development artifacts."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import zipfile

import numpy as np

from development_quality import quality
from observables import array_sha, observed


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load(here):
    spec = json.loads((Path(here) / "OLD_DATA.json").read_text())
    payload = {key: Path(row["path"]).read_bytes() for key, row in spec["files"].items()}
    if any(digest(payload[key]) != row["sha256"] for key, row in spec["files"].items()):
        raise ValueError("Development identity differs; new data cannot be a training input")
    audit = json.loads(payload["independent_quality"])
    if not audit["complete"] or audit["failures"] or audit["fatal"] or audit["comparisons"] != 1248:
        raise ValueError("The completed independent old-quality audit is required")
    images = json.loads(payload["image_metadata"])
    if len(images) != 8:
        raise ValueError("One complete old-content batch is required")
    episodes, evidence = [], []
    with np.load(BytesIO(payload["inputs"]), allow_pickle=False) as inputs, \
            np.load(BytesIO(payload["noises"]), allow_pickle=False) as noises, \
            np.load(BytesIO(payload["finish_outputs"]), allow_pickle=False) as finishes, \
            zipfile.ZipFile(BytesIO(payload["prefix_zip"])) as prefixes:
        old = json.loads(prefixes.read("results/RESULT.json"))
        if (not old["complete"] or old["failures"]
                or [r["key"] for r in old["cases"]] != spec["cohort_order"]):
            raise ValueError("The twelve ordered original cohorts are required")
        for row in old["cases"]:
            key = row["key"]
            seed, posterior = key.split("_")[:2]
            base = observed(inputs[seed + "__" + posterior + "__context"])
            context = base if "_matched_" in key else base[(np.arange(8) + 1) % 8]
            noise = observed(noises[seed + "__flow_noise"])
            if array_sha(context) != row["context_sha256"] or array_sha(noise) != row["initial_noise_sha256"]:
                raise ValueError("Original context/noise binding differs")
            states = {0: noise.copy()}
            hashes = {0: array_sha(noise)}
            for step in (1, 7):
                item = next(r for r in row["checkpoints"] if r["step"] == step)
                packed = prefixes.read("results/" + item["file"])
                if digest(packed) != item["sha256"]:
                    raise ValueError("Original prefix file differs")
                with np.load(BytesIO(packed), allow_pickle=False) as checkpoint:
                    state = observed(checkpoint["state"]).copy()
                    meta = json.loads(checkpoint["metadata"].item())
                if (meta["step"] != step or meta["spent_nfe"] != 2 * step
                        or meta["binding"]["context_sha256"] != array_sha(context)
                        or meta["binding"]["initial_noise_sha256"] != array_sha(noise)
                        or array_sha(state) != item["state_sha256"]
                        or array_sha(state) != meta["state_sha256"]):
                    raise ValueError("Original accepted prefix identity differs")
                states[step], hashes[step] = state, array_sha(state)
            values, labels = {}, {}
            for step in (0, 1, 7):
                values[step], labels[step] = quality(finishes, key + "__finish" + str(step))
            episodes.append({"key": key, "context": context.copy(), "noise": noise.copy(),
                             "states": states, "quality": values})
            evidence.append({"key": key, "state_sha256": hashes,
                             "context_sha256": array_sha(context), "noise_sha256": array_sha(noise),
                             "labels": labels})
    return episodes, {"input_sha256": {k: r["sha256"] for k, r in spec["files"].items()},
                      "image_metadata": images, "cohorts": evidence, "content_batches": 1,
                      "labels_are_development_only": True}
