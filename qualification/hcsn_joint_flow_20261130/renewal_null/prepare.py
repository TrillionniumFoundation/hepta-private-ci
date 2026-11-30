"""Rehydrate exact curator clocks and compress hashed measured square currents losslessly."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rehydrate(research, sibling, out):
    verify = sibling / "verify_sources.py"
    expected = json.loads((sibling / "source_validation.json").read_text())
    assert digest(verify) == expected["source_sha256"]
    assert digest(sibling/"trial_panel.json") == expected["trial_panel_sha256"]
    module_spec = importlib.util.spec_from_file_location("original_clock_reader", verify)
    reader = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(reader)
    original, meta = reader.load(research)
    panel = json.loads((sibling/"trial_panel.json").read_text())["trials"]
    assert len(original) == len(panel) == 110 and meta["max_sample_grid_error"] < 1e-7
    sources = json.loads((research/"allen_drive/external-sources.json").read_text())
    manifest = {str(r["donor"]):r for r in sources["records"]}
    kept = []
    for full, brief in zip(original, panel):
        assert all(full[key] == brief[key] for key in ("n","fs","donor","sweep","stimulus"))
        assert np.array_equal(full["grid"],brief["grid"]) and np.array_equal(full["true"],brief["true"])
        if full["stimulus"] != "Long Square":
            continue
        # Re-check against the stored, pre-normalization pA representation.
        r = manifest[full["donor"]]
        idx = next(i for i,s in enumerate(r["sweeps"]) if s["sweep"] == full["sweep"])
        path = research/"allen_drive/working/external"/f"{r['donor']}-{r['specimen']}.npz"
        with np.load(path) as z:
            current = z[f"i{idx}"].astype(np.float64)
        assert np.max(np.abs(current-100*full["input"])) < 1e-10
        split = np.r_[0, np.flatnonzero(np.diff(current) != 0)+1, len(current)]
        runs = [[int(end-start), float(current[start])] for start,end in zip(split[:-1],split[1:])]
        reconstruction = np.concatenate([np.repeat(value,n) for n,value in runs])
        assert np.array_equal(current, reconstruction)
        kept.append({"donor":full["donor"],"sweep":full["sweep"],"fs":full["fs"],
                     "bins":full["n"],"current_pA_runs":runs,
                     "raw_current_float64_le_sha256":hashlib.sha256(current.astype("<f8").tobytes()).hexdigest()})
    assert len(kept) == 82
    row = {"trial_panel_sha256":expected["trial_panel_sha256"],"source_reader_sha256":digest(verify),
           "raw_manifest_sha256":digest(research/"allen_drive/external-sources.json"),
           "max_clock_error_in_ticks_all_110":meta["max_sample_grid_error"],"sources":meta["nwb_sources"],
           "original_full_source_hashes":meta["input_hashes"],"currents":kept}
    out.write_text(json.dumps(row,indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("research",type=Path)
    parser.add_argument("sibling",type=Path)
    parser.add_argument("--out",type=Path,default=HERE/"current_panel.json")
    args = parser.parse_args()
    rehydrate(args.research, args.sibling,args.out)
