"""Observe the result of a controlled literal intervention through the original software oracle."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import random
import re
import sys
import traceback

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from verify_software_credit import canonical, cost, difference, features, put, sha

def substitute(family,source,params):
    if family=="affine_clip":
        old=f"min({params['hi']},"
        new=f"min({params['hi']+1},"
    elif family=="interval_count":
        old=f"< {params['hi']})"
        new=f"< {params['hi']+1})"
    elif family=="stable_unique":
        old=f"[:{params['limit']}]"
        new=f"[:{params['limit']-1}]"
    elif family=="window_sum":
        old=str(params["width"])
        new=str(params["width"]-1)
    elif family in ("split_clean","remove_prefix"):
        name="sep" if family=="split_clean" else "prefix"
        old=repr(params[name])
        new=repr(params[name]+"x")
    else:
        raise ValueError(family)
    count=source.count(old)
    assert count==(2 if family=="window_sum" else 1),(family,old,count)
    return source.replace(old,new)

def typed_literals(spec):
    strings={("str",ast.literal_eval(v)) for v in re.findall(r"""'[^']*'|"[^"]*" """.strip(),spec)}
    integers={("int",int(v)) for v in re.findall(r"(?<![A-Za-z0-9_])-?\d+(?![A-Za-z0-9_])",spec)}
    return strings|integers

def grounded(source,spec):
    wanted=typed_literals(spec)
    values=[]
    class Literals(ast.NodeVisitor):
        def visit_UnaryOp(self,node):
            if isinstance(node.op,(ast.USub,ast.UAdd)) and isinstance(node.operand,ast.Constant) and type(node.operand.value) is int:
                values.append(("int",ast.literal_eval(node)))
            else:
                self.generic_visit(node)
        def visit_Constant(self,node):
            if type(node.value) in (int,str):
                values.append((type(node.value).__name__,node.value))
    Literals().visit(ast.parse(source))
    return sum(v in wanted for v in values),values,sorted(wanted)

def run(repo,training,out):
    start=cost()
    sys.path.insert(0,str(repo))
    from experiments.verification_cell_verify1 import software_tasks as tasks,model_protocol as mp
    fit=training.read_bytes()
    assert sha(fit)=="21ef39f8821834c9f1cb3c619642b5cb25355ebd471872e5077dc12b78775f65"
    stats=json.loads(fit)
    assert all(sha(Path(m.__file__).read_bytes())==stats["sources"][m.__name__] for m in (tasks,mp))
    beta=np.frombuffer(bytes.fromhex(stats["weights_fp64_le_hex"]),dtype="<f8")
    rng=random.Random(int.from_bytes(hashlib.sha256(b"hepta-perc-literal-20261209").digest()[:8],"little"))
    pairs=[]; frozen=[]; pre=cost()
    for family,builder in tasks.BUILDERS.items():
        for group in range(8):
            task=builder(rng,240+group)
            a=task["sources"][0]
            b=substitute(family,a,task["parameters"])
            pair=[]
            for source in (a,b):
                public={"schema":"hepta.software-view.v1","context":tasks.CONTEXTS[family],"specification":task["spec"],"source":source}
                pair.append({"task_id":mp.digest(public),"public":public,"parameters":task["parameters"],"inputs":task["inputs"],"family":family})
            order_seed=sha(canonical(["hepta-perc-literal-pair-order",family,group]))
            random.Random(int(order_seed,16)).shuffle(pair)
            ids=[c["task_id"] for c in pair]
            t=cost(); bas=min(range(2),key=lambda j:ids[j]); bc=difference(t)
            t=cost(); X=[features(c["public"]["source"]) for c in pair]; scores=[float(x@beta) for x in X]
            ridge=min(range(2),key=lambda j:(-scores[j],ids[j]));rc=difference(t)
            t=cost(); lit=[grounded(c["public"]["source"],c["public"]["specification"]) for c in pair]
            lit_scores=[v[0] for v in lit]; chosen=min(range(2),key=lambda j:(-lit_scores[j],ids[j]));gc=difference(t)
            words=[x.astype("<f8").tobytes() for x in X]
            frozen.append({"family":family,"group":group,"ids":ids,"source_views":[c["public"] for c in pair],"feature_words":[x.hex() for x in words],
                "words_equal":words[0]==words[1],"ridge_scores":scores,"grounded_scores":lit_scores,"literal_observations":lit,
                "choices":{"sha":bas,"ridge":ridge,"grounded":chosen},"predecision_cost":{"sha":bc,"ridge":rc,"grounded":gc}})
            pairs.append(pair)
    seal=put(out/"BEFORE-OUTCOMES.json",{"protocol_commit":"ffc2c9f359b616827d42eded7bb1d411edc71733","rows":frozen,"original_inputs":pairs,"cost":difference(pre)})
    observations=[]; rows=[]
    for pair,rec in zip(pairs,frozen,strict=True):
        obs=[tasks.execute(c) for c in pair]
        assert all(o["returncode"]==0 and o["task_id"]==c["task_id"] for c,o in zip(pair,obs))
        labels=[int(not o["goal_error"]) for o in obs]
        observations.append(obs)
        rows.append({"family":rec["family"],"group":rec["group"],"labels":labels,"opposite_labels":labels[0]!=labels[1],
                     "collision":rec["words_equal"],"grounded_tie":rec["grounded_scores"][0]==rec["grounded_scores"][1],
                     "success":{k:labels[v] for k,v in rec["choices"].items()}})
    obs_sha=put(out/"ORIGINALS.json",{"prior":seal,"oracle":observations})
    collisions=sum(r["collision"] for r in rows)
    discord=sum(r["collision"] and r["opposite_labels"] for r in rows)
    wins={k:sum(r["success"][k] for r in rows) for k in ("sha","ridge","grounded")}
    report={"pairs":len(rows),"collisions":collisions,"discordant_collisions":discord,"minimum_candidate_classification_errors_for_any_head_on_same_feature_plus_spec":discord,
        "candidate_observations":96,"actual_child_processes":96,"actual_contract_inputs_checked":sum(o["checked_cases"] for x in observations for o in x),
        "grounded_ties":sum(r["grounded_tie"] for r in rows),"first_choice_correct":wins,
        "per_family":{f:{k:sum(r["success"][k] for r in rows if r["family"]==f) for k in wins} for f in tasks.BUILDERS},
        "preregistered_mechanism_pass":collisions==48 and discord==48 and wins["grounded"]>=45,"all_rows":rows,"predecision_sha256":seal,
        "oracle_sha256":obs_sha,"inherited_model_sha256":sha(fit),"cost":difference(start),"adoption":False}
    print(json.dumps({"result_sha256":put(out/"RESULT.json",report),"mechanism":report["preregistered_mechanism_pass"],"wins":wins,"discordant_collisions":discord}),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path,required=True);p.add_argument("--training",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    a=p.parse_args();a.out.mkdir(mode=0o700)
    try:run(a.repo.resolve(),a.training,a.out)
    except BaseException as exc:
        put(a.out/"FAILURE.json",{"error":repr(exc),"traceback":traceback.format_exc()})
        raise
