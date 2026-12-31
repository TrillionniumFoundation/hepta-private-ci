"""Training-only development diagnostic on the already observed R2 archive."""
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import time
import uuid
import zipfile

import numpy as np
import scipy

from .lp import fit_candidates


R2_ARCHIVE_SHA256 = "7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9"


def main(archive_path, output_directory):
    started = time.perf_counter()
    output = Path(output_directory)
    output.mkdir(parents=True, exist_ok=False)
    archive_bytes = Path(archive_path).read_bytes()
    if hashlib.sha256(archive_bytes).hexdigest() != R2_ARCHIVE_SHA256:
        raise ValueError("The original R2 development archive is required")
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        training_bytes = archive.read("results/TRAIN_EPISODES.jsonl.gz")
        field_bytes = archive.read("results/FIELDS.npz")
    rows = [json.loads(line) for line in gzip.decompress(training_bytes).splitlines()]
    if len(rows) != 384 or any(r["split"] != "train" for r in rows):
        raise ValueError("Only the 384 existing training rows are admitted")
    labels = np.array([r["label"] for r in rows])
    kinds = np.array([r["kind"] for r in rows])
    fields, fitted = {}, {}
    with np.load(io.BytesIO(field_bytes), allow_pickle=False) as old:
        metadata = json.loads(old["metadata"].tobytes())
        if metadata["binding"]["protocol_commit"] != "cd00163976b05174ff207b935dad3917942df479":
            raise ValueError("Unexpected prior-field source")
        for representation in ("hcsn", "ewma"):
            features = np.array([r["features"][representation] for r in rows], dtype=np.float64)
            proposed, info = fit_candidates(features, labels, kinds, old[representation + "_prior"])
            fields.update({representation + "_" + k: v for k, v in proposed.items()})
            fitted[representation] = info
            print(json.dumps(dict(representation=representation,
                lp_calls=info["actual_lp_calls"],
                candidates={k:dict(status=v["status"],admitted=v["admitted"]) for k,v in info["candidates"].items()})), flush=True)
    here = Path(__file__).resolve().parent
    result = dict(
        schema="hepta.hcsn.task-margin-train-development.v1",
        execution_id=str(uuid.uuid4()), utc=datetime.now(timezone.utc).isoformat(),
        provider=os.environ.get("HCSN_EXECUTION_PROVIDER", "unspecified CPU"),
        versions=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__),
        source_sha256={name:hashlib.sha256((here/name).read_bytes()).hexdigest()
                       for name in ("guard.py","lp.py","development.py")},
        original_archive_sha256=R2_ARCHIVE_SHA256,
        data_members_decoded=["results/TRAIN_EPISODES.jsonl.gz","results/FIELDS.npz"],
        decoded_calibration_or_heldout_members=False,
        prior_r2_test_is_already_observed_design_context=True,
        training_record_sha256=hashlib.sha256(training_bytes).hexdigest(),
        rows=len(rows), independent_seed_pairs=len({r["seed"] for r in rows}),
        core_forward_calls=0, actual_lp_calls=sum(v["actual_lp_calls"] for v in fitted.values()),
        fitted=fitted, runtime_seconds=time.perf_counter()-started,
        scope="Development evidence on old training features only. Not new held-out evidence or production adoption. No evaluation on R2 calibration/heldout or new R3 seeds.")
    with (output/"FIELDS.npz").open("xb") as handle:
        np.savez(handle, **fields)
    result["field_archive_sha256"] = hashlib.sha256((output/"FIELDS.npz").read_bytes()).hexdigest()
    with (output/"RESULTS.json").open("x",encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps(result,separators=(",",":")), flush=True)


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--archive", required=True)
    parser.add_argument("--output-directory", required=True)
    args=parser.parse_args()
    main(args.archive,args.output_directory)
