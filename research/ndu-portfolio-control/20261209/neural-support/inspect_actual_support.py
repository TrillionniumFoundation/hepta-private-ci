"""Read frozen output packets and estimate support *counts*, never an off-policy value.
No neural model is instantiated. Public event is the observed after-state core[0].event[0,0].
"""
from collections import Counter,defaultdict
from pathlib import Path
import hashlib,io,json,sys
import torch

VERIFIED="1c3c6fb00c5a92a1f3b101e42f3d0a9ef0aa75fed29e507b21d06bd358b8a05d"
ACTIONS=("shared","text","audio","image","video")
def h(b):return hashlib.sha256(b).hexdigest()
def main(root,out):
    if not __debug__:raise RuntimeError("requires checked assertions")
    assert h((root/"VERIFIED.json").read_bytes())==VERIFIED
    qual=root/"retained"/"qualification"
    all_task=sorted(qual.rglob("TASK.json")); all_path=sorted(qual.rglob("PATH.json"))
    assert len(all_task)==8 and len(all_path)==32 and not out.exists()
    out.mkdir();rows=[];seen=set();cells=defaultdict(Counter);stop=Counter(); sequ=Counter()
    by_case={}; public=set();masks=set();np=0;ndyn=0;packet_size=0
    for task in all_task:
        t=json.loads(task.read_bytes())
        assert t["actual_complete_paths"]==4 and t["actual_core_transitions"]==12
        case=t["case"]["case_id"];pub=t["public_sha256"];public.add(pub);masks.add(t["case"]["mask"])
        paths=sorted(task.parent.rglob("PATH.json"));assert len(paths)==len(t["paths"])==4
        for p,tr in zip(paths,t["paths"]):
            b=p.read_bytes();x=json.loads(b)
            assert p not in seen and h(b)==tr["path_sha256"] and x["particle"]["index"]==tr["particle"]
            seen.add(p);acts=[];bits=[];prefix="ROOT";cell_tr=[]
            assert x["status"]==tr["status"]=="delivered" and x["stop_receipt"]["action"]=="stop"
            assert len(x["core_transitions"])==3
            previous=x["initial_state"]["tensor_tree_sha256"]
            for i,c in enumerate(x["core_transitions"]):
                y=p.parent/("CORE-%02d.json"%i); yy=json.loads(y.read_bytes())
                assert yy==c and yy["index"]==i and yy["before_state_sha256"]==previous
                previous=yy["after_state_sha256"]
                a=yy["transition"]["action"];assert a in ACTIONS
                rr=yy["raw"];z=p.parent/rr["path"]
                assert z.parent==p.parent and z.is_file() and not z.is_symlink()
                b=z.read_bytes();assert len(b)==rr["bytes"] and h(b)==rr["file_sha256"]
                v=torch.load(io.BytesIO(b),map_location="cpu",weights_only=True)
                e=v["after_state"]["core"][0]["event"][0,0].item()
                assert e in (0,1) and v["auxiliary"]["sampled_receipt"]["action"]==a
                key=prefix+"|"+a;cells[key][int(e)]+=1
                cell_tr.append(dict(key=key,bit=int(e),core_sha256=h(b)))
                acts.append(a);bits.append(int(e));prefix+=("/"+a+str(int(e)))
                np+=1;packet_size+=len(b)
            stop[prefix]+=1;seq=tuple(acts+["stop"]);sequ[seq]+=1
            ndyn+=int(len(set(acts))>1)
            rows.append(dict(path=p.relative_to(qual).as_posix(),path_sha256=tr["path_sha256"],case=case,public_sha256=pub,mask=t["case"]["mask"],training=t["training"],slot=task.relative_to(qual).parts[0],sequence=list(seq),bits=bits,events=cell_tr,credits=x["service_account"]["spent_service_credits"]))
        by_case[task.relative_to(qual).as_posix()]=dict(case=case,public=pub,mask=t["case"]["mask"],training=t["training"])
    assert seen==set(all_path) and len(rows)==32 and np==96 and sum(stop.values())==32
    # Independent combinatorics: H=3, five content actions each with a binary observed event.
    controllable=sum(10**d for d in range(3));possible=5*controllable
    assert possible==555
    report=dict(schema="hepta.actual-qualification.action-support-audit.v1",complete_source_readback_sha256=VERIFIED,neural_model_calls=0,autograd_calls=0,optimizer_updates=0,media_redecoded=0,
                task_count=len(all_task),paths=len(rows),raw_packets_verified=np,packet_bytes=packet_size,
                distinct_public_hashes=len(public),masks=sorted(masks),task_population=by_case,
                observed_sequences={",".join(k):v for k,v in sequ.items()},variable_content_paths=ndyn,
                observed_cell_counts={k:dict(v) for k,v in sorted(cells.items())},pooled_visited_cells=len(cells),
                structural_action_chance_cells=possible,unvisited_structural_cells=possible-len(cells),
                stop_histories=dict(sorted(stop.items())),support_scope="coverage pooled across public inputs, slots and before/after learned parameters; no single-context confidence claim",rows=rows)
    raw=(json.dumps(report,sort_keys=True,indent=2)+"\n").encode()
    (out/"SUPPORT.json").write_bytes(raw)
    print(json.dumps({k:v for k,v in report.items() if k not in ("rows","task_population")}|{"source_sha256":h(Path(__file__).read_bytes()),"actual_bytes":len(raw),"report_sha256":h(raw)},sort_keys=True))

if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
