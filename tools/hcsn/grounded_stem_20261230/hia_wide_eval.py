"""Run one physical scale in a fresh CPU process. JSON on stdout, progress on stderr."""
from pathlib import Path
from hashlib import sha256
from contextlib import contextmanager
from itertools import permutations
from time import monotonic_ns,process_time_ns
import sys,resource,os,json
import numpy as np
if __package__:
    from . import hia_wide as w
else:
    import hia_wide as w
from tools.hcsn.grounded_stem_20261230 import hia_child_eval as old

need,h=w.need,w.h
HERE=Path(__file__).resolve().parent


def pins():
    paths=[h.ROOT/n for n in (*old.INPUTS,"hia_child_results.json","hia_child.py","hia_child_eval.py")]
    paths.extend([HERE/"hia_wide.py",HERE/"hia_wide_eval.py"])
    return {p.name:sha256(p.read_bytes()).hexdigest() for p in paths}


def inspect(bank,values,ids,model):
    obs,errors,latent=w.read(bank,ids)
    expected=np.zeros(bank.writable.shape,dtype="<i8")
    for name,field in values.items():
        w.extract(expected,name)[:]=field
    need(np.array_equal(expected,bank.writable) and np.array_equal(obs,expected[ids]),"physical mismatch")
    worst=np.unravel_index(errors.argmax(),errors.shape)
    info=dict(rows=len(ids),model=model,positions=int(obs.size),rounded=h.fingerprint(obs),
              latent=w.raw(latent),block=w.raw(bank.w[h.TENSOR]),error=float(errors.max()),
              worst=[int(ids[worst[0]]),int(worst[1])],act_latent=w.raw(latent[:,-7:]))
    if len(ids)==len(bank.x):
        fields={}
        for key,(lo,hi,a,b) in w.layout(len(obs)).items():
            part=w.extract(obs,key)
            fields[key]=dict(logical=h.fingerprint(part),raw=w.raw(latent[:,bank.out][:,a:b]),
                active=int(np.count_nonzero(part)),active_rows=int(part.any(axis=1).sum()),
                error=float(errors[:,a:b].max()))
        info["roles"]=fields
    return info,obs,latent


def compare(one,two,start):
    old=one[:,:start]
    new=two[:,:start]
    return dict(unprotected_changed=int(np.count_nonzero(old!=new)),unprotected_total=int(new.size),
                max_unprotected=float(abs(old-new).max()))


def negatives(child,data):
    before=w.raw(child.w[h.TENSOR])
    failures=[]
    for key,table in (("clinc",data["clinc"]),("stress",data["stress"].astype("<f4")),
                      ("stress",np.full_like(data["stress"],13)),("stress",data["stress"][:-1]),
                      ("reserve",data["turn"]),("stress",np.zeros_like(data["stress"]))):
        try:
            w.install(child,key,table)
        except ValueError as exc:
            failures.append(str(exc))
        else:
            raise ValueError("invalid edit accepted")
    need(before==w.raw(child.w[h.TENSOR]),"negative control mutated child")
    return failures


def run(weights,scale):
    entry=monotonic_ns(),process_time_ns()
    timing={}
    @contextmanager
    def timed(label):
        a,b=monotonic_ns(),process_time_ns()
        yield
        timing[label]=dict(wall_ns=monotonic_ns()-a,cpu_ns=process_time_ns()-b)
        print(scale,label,round(timing[label]["wall_ns"]/1e9,3),file=sys.stderr,flush=True)
    config=h.frozen("scale_results.json")["scales"][scale]
    reference=h.frozen("hia_child_results.json")
    origin=pins()
    with timed("template_and_bank"):
        parent=w.empty(weights,scale)
    n=len(parent.x)
    d=parent.cfg.width
    ids=np.arange(n)
    probes=np.array([0,1,47,48,960,961,1016,1017,1962,1963,2028,2029,n-1]
                    +([2047,2048,2049,2500] if n>2048 else []))
    need(len(set(probes))==len(probes),"probes")
    start=d-7-w.WIDTH
    private=int(parent.w[h.TENSOR].nbytes)
    old_names=w.ORIGINAL
    values=dict(h.roles(),stress=w.stress(n))
    baseline={k:values[k] for k in old_names}
    live=dict(baseline,draft=values["draft"])
    strict=dict(baseline,draft=h.slot_rows(True))
    records={}
    def observe(bank,tag,table,probe=False):
        with timed(tag+"_hash"):
            key=bank.digest()
        with timed(tag+"_read_check"):
            rec,y,latent=inspect(bank,table,probes if probe else ids,key)
        with timed(tag+"_act"):
            rec["actions"]=bank.actions()
            need(rec["actions"]==parent.ref,"ACT")
        records[tag]=rec
        return y,latent
    blank=parent.base
    with timed("base_install"):
        for key in old_names:
            w.install(parent,key,baseline[key])
    _,before=observe(parent,"parent",baseline)
    with timed("child_fork_hash"):
        child=w.fork(parent)
    need(child.base==records["parent"]["model"],"parent identity")
    with timed("child_install"):
        w.install(child,"draft",live["draft"])
    rejected=negatives(child,values)
    normal,after=observe(child,"child",live)
    impact={"draft":compare(before,after,start)}
    del before
    edits={"draft":w.changes(parent,child,"draft")}
    with timed("sibling_fork_hash"):
        sibling=w.fork(parent)
    with timed("sibling_install"):
        w.install(sibling,"draft",strict["draft"])
    alt,_=observe(sibling,"sibling",strict)
    edits.update(sibling=w.changes(parent,sibling,"draft"),between=w.changes(child,sibling,"draft"))
    with timed("draft_behavior"):
        def legacy_layout(table):
            projected=np.zeros((h.HEIGHT,h.WIDTH),dtype="<i8")
            for role in h.NAMES:
                h.extract(projected,role)[:]=w.extract(table,role)
            return projected
        drafts=old.compare_drafts(legacy_layout(normal),legacy_layout(alt))
        need(drafts==reference["draft"],"draft behavior")
    del alt,normal
    with timed("stress_fork_hash"):
        load=w.fork(child)
    need(load.base==records["child"]["model"],"child identity")
    with timed("stress_install"):
        w.install(load,"stress",values["stress"])
    stress,latent=observe(load,"stress",values)
    impact["stress"]=compare(after,latent,start)
    edits["stress"]=w.changes(child,load,"stress")
    with timed("field_diagnostic"):
        field=w.field(load,latent,stress)
    full=("parent","child","sibling","stress")
    for tag in full:
        rec=records[tag]
        need(rec["act_latent"]==records["parent"]["act_latent"],"ACT suffix drift")
        for key in (*old_names,"reserve"):
            need(rec["roles"][key]["raw"]==records["parent"]["roles"][key]["raw"],"field drift")
        ref=reference["records"][{"parent":"add_alarm","stress":"child"}.get(tag,tag)]
        for key in h.NAMES:
            need(rec["roles"][key]["logical"]==ref["roles"][key]["logical"],"0.1B mismatch")
    need(records["stress"]["roles"]["draft"]["raw"]==records["child"]["roles"]["draft"]["raw"],
         "stress changed draft")
    need(records["stress"]["error"]<=field["derived_bound"]+1e-12,"field bound")
    # Reuse the private stress branch. Parent, normal and stricter siblings stay live.
    w.extract(load.writable,"stress").fill(0)
    observe(load,"undo_stress",live,True)
    w.extract(load.writable,"draft").fill(0)
    observe(load,"undo_draft",baseline,True)
    load.writable.fill(0)
    with timed("clear_hash"):
        need(load.digest()==blank,"clear")
    # Test all 4! production-role orders. Then stress-first and reversed role order.
    with timed("permutations"):
        orders=[]
        for order in permutations(h.NAMES):
            load.writable.fill(0)
            for key in order:
                w.install(load,key,live[key])
            need(w.raw(load.w[h.TENSOR])==records["child"]["block"],"permutation")
            orders.append(order)
        load.writable.fill(0)
        for key in reversed(w.NAMES):
            w.install(load,key,values[key])
    observe(load,"reverse_replay",values,True)
    for key,expected in (("undo_stress","child"),("undo_draft","parent"),("reverse_replay","stress")):
        need(all(records[key][j]==records[expected][j] for j in ("block","model")),"restoration")
    with timed("surviving_hashes"):
        for key,obj in (("child",child),("parent",parent),("sibling",sibling)):
            need(obj.digest()==records[key]["model"],"survivor")
    need(pins()==origin,"dependency drift")
    result=dict(schema="hia_wide_v1",scale=scale,width=d,layers=parent.cfg.layers,layout=w.layout(n),
        weights=config["parameters"],weight_bytes=config["parameter_bytes"],origin=config["ordered_f32_sha256"],
        act_template=parent.origin,blank=blank,template_to_blank_cells=parent.changed,positions=n*w.WIDTH,
        codes=w.raw(parent.x),private_matrix_bytes=private,private_forks=3,full_sweeps=len(full),
        namespace_probe_ids=probes.tolist(),batch=w.BATCH,records=records,edits=edits,impact=impact,field=field,
        draft=drafts,orders=len(orders),rejected=rejected,pins=origin,act=parent.ref,
        f32_hash_restores=["undo_stress","undo_draft","clear","reverse_replay"],real_dialogues=0,device_actions=0,
        cpu_threads={k:os.getenv(k) for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS")},
        python=sys.version.split()[0],numpy=np.__version__,timing=timing,wall_ns=monotonic_ns()-entry[0],
        cpu_ns=process_time_ns()-entry[1],maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    return result


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]),sys.argv[2]),sort_keys=True,indent=2,allow_nan=False))
