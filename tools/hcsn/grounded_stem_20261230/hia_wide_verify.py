"""Check the recorded observations against independently assembled roles. No weights needed."""
from pathlib import Path
from hashlib import sha256
import json,sys
import numpy as np
if __package__:
    from . import hia_wide as w,hia_wide_eval as run
else:
    import hia_wide as w,hia_wide_eval as run

h,need=w.h,w.need
HERE=Path(__file__).resolve().parent


def read(path):
    return json.loads(Path(path).read_bytes())


def check(d):
    scale=d["scale"]
    dim,layers=w.SCALES[scale]
    n=dim-7
    ref=h.frozen("scale_results.json")["scales"][scale]
    prev=h.frozen("hia_child_results.json")
    need(d["schema"]=="hia_wide_v1" and d["pins"]==run.pins(),"source pins")
    need(d["origin"]==ref["ordered_f32_sha256"] and d["weights"]==ref["parameters"]
         and d["weight_bytes"]==4*d["weights"] and d["width"]==dim and d["layers"]==layers,"source")
    need(d["act_template"]==h.frozen("physical_ui_results.json")["scales"][scale]["template_sha256"]
         and d["act"]["count"]==129 and d["act"]["integer"]==prev["act"]["integer"],"ACT")
    need(d["private_matrix_bytes"]==4*dim*dim and d["private_forks"]==3 and d["batch"]==256
         and d["positions"]==n*1024 and d["full_sweeps"]==4 and d["orders"]==24,"capacity")
    need(d["layout"]=={k:list(v) for k,v in w.layout(n).items()} and d["draft"]==prev["draft"],"contract")
    need(len(d["rejected"])==6 and d["real_dialogues"]==d["device_actions"]==0,"scope")
    code=w.codes(n)
    need(d["codes"]==w.raw(code.astype("<f4")),"code digest")
    sign=np.where(code>0,1,-1).astype("i1")
    gram=sign@sign.T
    need(np.all(np.diag(gram)==32),"norm")
    np.fill_diagonal(gram,-32)
    neighbors=int((gram==16).sum(axis=1).max())
    need(gram.max()==16 and neighbors=={2041:76,2553:92}[n],"minimum distance")
    roles=h.roles()
    base={k:v for k,v in roles.items() if k!="draft"}
    alt={**base,"draft":h.slot_rows(True)}
    stress={**roles,"stress":w.stress(n)}
    need(len(np.unique(stress["stress"],axis=0))==n,"stress aliases")
    cases={"parent":base,"child":roles,"sibling":alt,"stress":stress}
    rollback={"undo_stress":"child","undo_draft":"parent","reverse_replay":"stress"}
    records=d["records"]
    need(set(records)==set(cases)|set(rollback),"records")
    need(len({records[k]["model"] for k in cases}|{d["blank"]})==5,"distinct models")
    expected_active={"turn":41,"clinc":1017,"alarm":1000,"draft":961,"stress":n}
    probes=d["namespace_probe_ids"]
    need(set(probes)>=set((0,960,1016,1017,2028,2029,n-1)) and (n<2048 or {2047,2048}<=set(probes))
         and len(set(probes))==len(probes),"boundaries")
    for tag,obs in records.items():
        roles_now=cases[rollback.get(tag,tag)]
        matrix=np.zeros((n,1024),dtype="<i8")
        for key,table in roles_now.items():
            w.extract(matrix,key)[:]=table
        if tag in rollback:
            target=records[rollback[tag]]
            need(obs["block"]==target["block"] and obs["model"]==target["model"],"rollback")
            matrix=matrix[probes]
            valid=probes
        else:
            need(obs["act_latent"]==records["parent"]["act_latent"],"ACT address stability")
            valid=range(n)
            for k,(lo,hi,a,b) in w.layout(n).items():
                part=obs["roles"][k]
                target=w.extract(matrix,k)
                need(part["logical"]==h.fingerprint(target) and part["active"]==np.count_nonzero(target)
                     and part["active_rows"]==(expected_active[k] if k in roles_now else 0),"role digest")
                if k in (*w.ORIGINAL,"reserve"):
                    need(part["raw"]==records["parent"]["roles"][k]["raw"],"old field drift")
                if k in h.NAMES:
                    refkey=dict(parent="add_alarm",stress="child").get(tag,tag)
                    need(part["logical"]==prev["records"][refkey]["roles"][k]["logical"],"legacy")
            need(max(v["error"] for v in obs["roles"].values())==obs["error"],"field maxima")
        need(obs["actions"]==d["act"] and obs["rows"]==len(matrix) and obs["positions"]==matrix.size
             and obs["rounded"]==h.fingerprint(matrix) and 0<=obs["error"]<.25
             and obs["worst"][0] in valid and 0<=obs["worst"][1]<1024,"observation")
    need(records["child"]["roles"]["draft"]["raw"]==records["stress"]["roles"]["draft"]["raw"],
         "stress draft")
    need(d["edits"]==dict(draft=645288,sibling=645288,between=10160,stress=n*84),"edit count")
    for change in d["impact"].values():
        need(0<change["unprotected_changed"]<=change["unprotected_total"]==n*(dim-1031)
             and change["max_unprotected"]>0,"unprotected")
    f=d["field"]
    epsilon=np.sqrt(f["row_error"]*f["column_error"])
    need(f["n"]==n and f["linear_dimension"]==n*1024 and f["unit"]>0 and f["margin"]>0
         and 0<epsilon==f["spectral_error_bound"]<1 and f["condition_bound"]==(1+epsilon)/(1-epsilon)
         and f["derived_bound"]==12*f["row_error"]+f["measured_residual"]
         and records["stress"]["error"]<=f["derived_bound"]+1e-12 and f["derived_bound"]<.25,"operator")
    for metric in ("wall_ns","cpu_ns"):
        need(0<sum(v[metric] for v in d["timing"].values())<=d[metric],"resource")
    return dict(scale=scale,max_error=max(v["error"] for v in records.values()),real_active=2017,
                max_neighbors_at_distance_8=neighbors,rows=n,protected_cells=n*1024)


def mutation_tests(d):
    from copy import deepcopy
    errors=[]
    for keys,new in [
        (("origin",),"bad"),(("codes",),"bad"),(("layout","alarm"),[0,1012,906,968]),
        (("records","child","actions","raw"),"bad"),(("records","sibling","roles","turn","raw"),"bad"),
        (("records","parent","rounded"),"bad"),(("records","stress","roles","stress","logical"),"bad"),
        (("records","undo_stress","model"),"bad"),(("field","margin"),-1),(("edits","between"),0)]:
        change=deepcopy(d)
        target=change
        for key in keys[:-1]:
            target=target[key]
        target[keys[-1]]=new
        try:
            check(change)
        except ValueError as exc:
            errors.append(str(exc))
        else:
            raise ValueError("accepted damaged record "+str(keys))
    return errors


def main(args):
    mutations=args[:1]==["--mutations"]
    if mutations:
        args=args[1:]
    paths=args or [HERE/"hia_wide_05.json",HERE/"hia_wide_1.json"]
    reports=[read(p) for p in paths]
    need(len(reports)==len({x["scale"] for x in reports}),"duplicate")
    output=[check(d) for d in reports]
    if mutations:
        for out,report in zip(output,reports,strict=True):
            out["rejected_mutations"]=mutation_tests(report)
    if len(reports)==2:
        a,b=reports
        need(a["draft"]==b["draft"] and a["act"]["integer"]==b["act"]["integer"],"scales")
    print(json.dumps(output,sort_keys=True))


if __name__=="__main__":
    main(sys.argv[1:])
