"""Rebuild every edited HCSN drive in memory using signed HIA binary32 row updates."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import tempfile
from time import perf_counter

import numpy as np

from tools.hcsn.internal_edit_20261228 import weights
from tools.hcsn.renewal_evidence_20261228.qualify_hia import require
if __package__:
    from .journal_hia import Editor, test, digest
else:
    from journal_hia import Editor, test, digest


def run(models, installed, receipt, editor):
    t0 = perf_counter()
    size, pin = receipt["size"], receipt["manifest"]
    folder = installed/size
    payload = (folder/"body.json").read_bytes()
    require(sha256(payload).hexdigest() == pin, "installed body fingerprint")
    manifest = json.loads(payload)
    require(manifest["preset"] == size and manifest["schema"] == "renewal.phrase-drive.v1"
            and manifest["parent"] == receipt["parent"], "body identity")
    factors = np.load(folder/"factors.npy", allow_pickle=False)
    require(factors.dtype == np.dtype("<f4") and factors.shape == (4, manifest["width"])
            and digest(factors) == manifest["factors_sha256"] == receipt["factors"],
            "factor identity")
    calls, start = editor.calls, editor.sites
    checks, n_changed, cumulative = [], 0, 0.
    with weights.Reader(models/size) as model:
        d, layers = model.cfg.width, model.cfg.layers
        require(model.size == size and model.identity == manifest["parent"]
                and d == manifest["width"] and layers == len(manifest["edited"])
                and layers == manifest["layers"], "parent identity")
        t1 = perf_counter()
        for i, record in enumerate(manifest["edited"]):
            name = f"blocks.{i}.drive.weight"
            filename = f"drive_{i:02d}.npy"
            require(record["block"] == name and record["name"] == filename, "layer identity")
            original = model.weight(name)
            require(original.shape == (d, d) and digest(original) == record["pre"], "parent layer")
            matrix = original.copy()
            a = perf_counter()
            for lane in range(4):
                editor.write(matrix, lane, factors[lane])
            cumulative += perf_counter()-a
            post = digest(matrix)
            changed = int(np.count_nonzero(matrix != original))
            require(post == record["post"] and changed == record["changed"], "edit mismatch")
            # Installed dense coefficients are only opened after this layer is rebuilt.
            reference = np.load(folder/filename, allow_pickle=False)
            require(reference.shape == matrix.shape and reference.dtype == matrix.dtype and
                    np.array_equal(reference.view("<u4"), matrix.view("<u4")), "saved layer bits")
            n_changed += changed
            checks.append(post)
            del matrix, original, reference
    sites = editor.sites-start
    require(n_changed == receipt["changed"] and sites == layers*d*d == receipt["edited_sites"],
            "incomplete installation")
    return dict(size=size, parent=model.identity, body=pin, factors=digest(factors),
                width=d, changed=n_changed, layers=layers, four_row_edits=4*layers,
                native_calls=editor.calls-calls, bitwise_f32_additions=sites,
                exact_saved_words=sites, checked_pre_and_post=len(checks),
                joined_post_sha256=sha256("".join(checks).encode("ascii")).hexdigest(),
                seconds=dict(load=t1-t0, native_with_oracle=cumulative,
                             verification_and_install=perf_counter()-t0))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("models", "installed", "pins"):
        parser.add_argument(name, type=Path)
    parser.add_argument("sizes", nargs="+", choices=weights.SIZES)
    a = parser.parse_args()
    pins = {r["size"]: r for r in map(json.loads, a.pins.read_text().splitlines())}
    with tempfile.TemporaryDirectory(prefix="hia-install-") as tmp:
        core = Editor(tmp)
        print(json.dumps(dict(scope="One-shot installation of each drive. No forward inference.",
                              build=core.report, checks=test(core), numpy=np.__version__)), flush=True)
        for size in a.sizes:
            print(json.dumps(run(a.models, a.installed, pins[size], core), allow_nan=False),
                  flush=True)


if __name__ == "__main__":
    main()
