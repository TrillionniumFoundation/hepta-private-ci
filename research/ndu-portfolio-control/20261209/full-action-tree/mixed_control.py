"""Deploy the precomputed constrained behavior policy against its feasible frozen comparator."""
from collections import Counter, defaultdict
from fractions import Fraction
import json
from pathlib import Path
import sys

import numpy as np
import torch

from deploy_full import compile_table
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
from history_only_controller_v1.forward import complete_history_path, file_sha, write_json
from history_only_controller_v1.policy import FrozenHistoryPolicy, POLICY_DENOMINATOR, all_histories
from proper_joint_data_v1.frozen.observable_codec_v3 import read_observation
from run_intervention import configure_model, seeds
from tree_model import canonical, quantized_kernel, read


def fit_table(source, public):
    weights = read(source)
    rows = {}
    for history in all_histories():
        row = weights.get(canonical(history.word), {"stop": POLICY_DENOMINATOR})
        legal = history.legal_actions()
        assert set(row).issubset(legal) and sum(row.values()) == POLICY_DENOMINATOR
        rows[history.key] = {a: str(row.get(a, 0)) for a in legal}
    return FrozenHistoryPolicy(tensor_digest(public), rows, {"frozen": file_sha(source), "cap": "13/20"})


def observed_value(paths, target):
    by_history = defaultdict(lambda: defaultdict(list))
    target_k = []
    credits = []
    for j, (receipt, obs) in enumerate(paths):
        h = tuple(tuple(v) for v in receipt["history_word"])
        for d, (action, _) in enumerate(h):
            by_history[h[:d]][action].append(j)
        by_history[h]["stop"].append(j)
        credits.append(receipt["service_account"]["spent_service_credits"])
        target_k.append(quantized_kernel(obs, target))
    values = {}
    for h in sorted(by_history, key=len, reverse=True):
        branches = by_history[h]
        n = sum(map(len, branches.values()))
        w = Fraction()
        for a, ids in branches.items():
            if a == "stop":
                w += sum(1 / (1 + target_k[j] + Fraction(190-credits[j], 760)) for j in ids) / n
            else:
                z = Fraction()
                for bit in (0, 1):
                    child = h + ((a, bit),)
                    if child in by_history:
                        nc = sum(map(len, by_history[child].values()))
                        z += Fraction(nc, len(ids)) * values[child]
                w += Fraction(len(ids), n) * z / (1 + z/16)
        values[h] = w
    n = len(paths)
    pairs = sum(quantized_kernel(paths[i][1], paths[j][1]) for j in range(n) for i in range(j))
    risk = Fraction(1) + (n + 2*pairs)/(n*n) - 2*sum(target_k)/n
    return {"U_plugin":float(1/values[()]), "W_plugin":float(values[()]), "R_V":float(risk),
            "R_unbiased":float(1+2*pairs/(n*(n-1))-2*sum(target_k)/n),
            "cost_mean":sum(credits)/n,"cost_max":max(credits), "action_counts":dict(Counter(a for r,_ in paths for a,_ in r["history_word"])),
            "early_stop_count":sum(len(r["history_word"])<3 for r,_ in paths), "observed_histories":len(values)}


def run(study, retained, root):
    plan = read(study/"MIXED_PLAN.json")
    tree_plan = read(root/"PLAN.json")
    coeff = root/"constrained-price-quarter-fit-v1/POLICY-065.json"
    oracle = root/"fit-v1/RESULT.json"
    assert file_sha(oracle) == plan["fit_oracle"]
    target_word = read(oracle)["profiles"]["1/4"]["caps"]["13/20"]["best_feasible_static_word"]
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    model, _ = configure_model(retained, tree_plan)
    digest = tensor_digest(model.state_dict())
    data = retained/"original-data/qualification"
    with np.load(data/tree_plan["input"], allow_pickle=False) as f:
        public = {k:torch.from_numpy(f[k].copy())[None] for k in f.files}
    target, _ = read_observation(data/"templates/config-000/media")
    frozen = {"best_static_word": target_word}
    policies = {"feedback":fit_table(coeff,public), "fixed":compile_table(frozen,"static",public,file_sha(oracle))}
    out = study/"real"
    out.mkdir(exist_ok=False)
    rows = defaultdict(list)
    for kind, pol in policies.items():
        write_json(out/(kind+".json"),pol.payload())
    for j in range(plan["fresh_seeds"]):
        stream = seeds(plan,"fresh",j,0)
        for kind, policy in policies.items():
            path = out/f"seed-{j:03d}"/kind
            with torch.no_grad():
                _, rec = complete_history_path(model,public,policy,out/(kind+".json"),stream,path,
                      {"study":plan["study"],"arm":kind,"frozen":file_sha(coeff if kind=="feedback" else oracle)})
            obs,pins = read_observation(path/"media")
            assert pins == rec["media_sha256"] and len(pins)==4
            rows[kind].append((rec,obs))
    assert tensor_digest(model.state_dict()) == digest
    result = {k:observed_value(paths,target) for k,paths in rows.items()}
    files = {p.relative_to(out).as_posix():[p.stat().st_size,file_sha(p)] for p in sorted(out.rglob("*")) if p.is_file()}
    n = plan["fresh_seeds"]
    assert sum(k.endswith("PATH.json") for k in files)==2*n and sum("/media/" in k for k in files)==8*n
    write_json(out/"FILES.json",files)
    write_json(out/"RESULT.json",{"status":"complete","frozen_policy":file_sha(coeff),"comparator_word":target_word,
              "fresh_paired_seeds":n,"actual_paths":2*n,"physical_media":8*n,"files":len(files),"bytes":sum(v[0] for v in files.values()),
              "file_manifest":file_sha(out/"FILES.json"),"empirical":result})
    print(result,flush=True)


if __name__=="__main__":
    run(*(Path(x) for x in sys.argv[1:]))
