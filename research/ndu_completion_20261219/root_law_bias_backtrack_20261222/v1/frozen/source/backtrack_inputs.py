"""Read only six frozen algebra documents; reconstruct each predeclared F64 candidate."""
import hashlib
import json
from pathlib import Path
from backtrack_math import SEEDS, admit, candidate, match_saved, need


def load_tables(root, checkpoint):
    root = Path(root)
    index = json.loads((root / "fixed_directions/INDEX.json").read_bytes())
    need(index["schema"] == "hepta.root-law-bias.backtrack-input-index.v1"
         and index["no_new_model_or_LP_execution"] is True, "fixed_direction_index")
    expected = {"fixed_directions/" + kind + "_" + str(s) + ".json"
                for kind in ("CERTIFICATE", "CANDIDATES") for s in SEEDS}
    need(set(index["files"]) == expected, "exact_six_direction_documents")
    tables, identity = {}, {}
    for seed in SEEDS:
        documents = []
        for kind in ("CERTIFICATE", "CANDIDATES"):
            checkpoint()
            name = "fixed_directions/" + kind + "_" + str(seed) + ".json"
            raw = (root / name).read_bytes()
            observed = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
            need(len(raw) <= 65536 and observed == index["files"][name], "frozen_direction_bytes")
            identity[name] = observed
            documents.append(json.loads(raw))
        certificate, saved = documents
        need(certificate["seed"] == seed
             and saved["schema"] == "hepta.interior-guard-patch.candidates.v1"
             and saved["seed"] == seed and saved["same_original_bias"] is True
             and saved["certificate"] == "CERTIFICATE_" + str(seed) + ".json"
             and len(saved["checks"]) == 8, "fixed_seed_candidate_table")
        parsed = admit(certificate)
        tables[seed] = []
        for k in range(8):
            checkpoint()
            proposed = candidate(parsed, k)
            match_saved(proposed, saved["checks"][k])
            tables[seed].append(proposed)
    return tables, dict(files=identity, original_lp_source=index["original_lp_source"],
        interior_result_source=index["interior_result_source"],
        original_proposals=index["original_proposals"],
        reused_reverse_API_calls=4608, new_reverse_API_calls=0,
        actual_endpoint_evaluations_here=0, no_USPS_result_selection=True)
