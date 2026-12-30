"""CPU full-network readback evidence for composite 0.1B slots. All writes are in RAM."""
from pathlib import Path
from hashlib import sha256
from itertools import permutations
from time import monotonic_ns
import json,sys
import numpy as np
from tools.hcsn.grounded_stem_20261230 import hia_draft_cases as cases
if __package__:
    from . import hia_child as h, hia_child_pft as pft
else:
    import hia_child as h, hia_child_pft as pft

need=h.need
HERE=Path(__file__).resolve().parent
OLD=("turn","clinc","alarm")
INPUTS=("massive_cell.py","alarm_cell.py","bind_cell.py","intent_cell.py","role_intent.py",
        "scale_replay.py","scale_visit_dense.py","scale_cold.py","physical_actions.py","sparse_field.py",
        "turn_resolve_physical.json","role_intent_readback.json","alarm_physical.json","bind_plan.json",
        "intent_weights.txt","massive_en.txt","massive_zh.txt","massive_es.txt","massive_fr.txt",
        "scale_results.json","physical_ui_results.json","hia_draft.py","hia_draft_cases.py")


def file_hash(path):
    return sha256(path.read_bytes()).hexdigest()


def raw(x):
    return sha256(np.ascontiguousarray(x)).hexdigest()


def old_pins():
    return dict(turn=h.frozen("turn_resolve_physical.json")["trajectory"][-1]["child"]["sha"],
                clinc=h.frozen("role_intent_readback.json")["patched"]["physical"],
                alarm=h.frozen("alarm_physical.json")["new"])


def original_turn_binding(bank):
    # Ordered raw bytes of the original turn subcircuit, including the unchanged ACT-side projection.
    parts=["input_projection.weight","input_projection.bias"]
    s=sha256()
    for name in parts:
        s.update(bank.w[name])
    for op in ("gate","time","drive"):
        for term in ("weight","bias"):
            s.update(bank.w["blocks.0."+op+"."+term][7:55])
    for layer in range(24):
        for term in ("weight","bias"):
            s.update(bank.w[f"blocks.{layer}.out."+term][979:1017])
    return s.hexdigest()


def independent(weights,tables):
    result={}
    for k,expected in old_pins().items():
        bank=h.m.Bank(weights,h.SCALE,tables[k])
        before=bank.digest()
        q,e=bank.sweep()
        need(before==bank.digest()==expected and np.array_equal(q,tables[k]),"standalone role")
        need(bank.actions()==bank.ref==h.frozen("turn_resolve_physical.json")["act"],"standalone ACT")
        result[k]=dict(physical=expected,logical=h.fingerprint(q),error=e,rows=len(q))
        if k=="turn":
            result[k]["binding"]=original_turn_binding(bank)
        print("individual",k,file=sys.stderr,flush=True)
        del bank
    return result


def observe(bank,name,values,snapshots):
    key=bank.digest()
    expected=np.zeros((h.HEIGHT,h.WIDTH),dtype="<i8")
    for k,t in values.items():
        h.extract(expected,k)[:]=t
    y,error,latent=h.read(bank)
    need(np.array_equal(y,expected) and np.array_equal(bank.writable,expected),"all positions "+name)
    actions=bank.actions()
    need(actions==bank.ref and key==bank.digest(),"ACT or mutation during sweep")
    start=bank.cfg.width-h.m.act.J-h.WIDTH
    protected=latent[:,start:-7]
    need(start==77 and protected.shape==expected.shape,"coordinates")
    fields={}
    for k,(n,lo,hi) in h.PLANS.items():
        part=h.extract(y,k)
        fields[k]=dict(logical=h.fingerprint(part),raw=raw(protected[:,lo:hi]),
                       active=int(np.count_nonzero(part)))
        need(not y[n:,lo:hi].any(),"unused role tail")
    snapshots[name]=dict(model=key,block=raw(bank.w[h.TENSOR]),all_positions=h.fingerprint(y),
                         latent=raw(latent),act=actions,error=error,roles=fields)
    print("composite",name,round(error,8),file=sys.stderr,flush=True)
    return y,latent


def changed(bank,other,name):
    # Both objects share all tensors except the output matrix being inspected.
    for key,x in bank.w.items():
        if key!=h.TENSOR:
            need(np.shares_memory(x,other.w[key]) and not other.w[key].flags.writeable,"shared immutable")
    source=bank.w[h.TENSOR]
    target=other.w[h.TENSOR]
    need(not np.shares_memory(source,target),"private matrix")
    delta=source.view("<u4")!=target.view("<u4")
    count=int(np.count_nonzero(delta))
    delta[77:1017,7:1024].T[:h.PLANS[name][0],h.PLANS[name][1]:h.PLANS[name][2]]=False
    need(count>0 and not delta.any(),"outside named rectangle")
    return count


def compare_drafts(full,variant):
    a,b=h.extract(full,"draft"),h.extract(variant,"draft")
    direct=[]
    modified=[]
    for s,i,v in cases.cases():
        t=(cases.NAMES[i],None if v==1440 else v)
        x,y=h.draft_step(a,s,*t),h.draft_step(b,s,*t)
        need(x==h.d.step(s,*t),"physical branch result")
        different=s!=0 and not s%2 and i==2 and v==1440
        need(y==((s-1,None) if different else x),"sibling policy")
        direct.append(x)
        modified.append(y)
    trace=[]
    state=0
    events=list(cases.mixed())
    for i,v in events:
        state,proposal=h.draft_step(a,state,cases.NAMES[i],None if v==1440 else v)
        trace.append((state,1440 if proposal is None else proposal))
    need(trace==cases.history(events),"stream")
    return dict(classes=len(direct),different=sum(x!=y for x,y in zip(direct,modified,strict=True)),
                original=cases.fp(direct),sibling=cases.fp(modified),stream=len(trace),sequence=cases.fp(trace),
                proposals=sum(v!=1440 for _,v in trace))


def negative(blank,tables):
    trial=h.fork(blank)
    h.install(trial,"turn",tables["turn"])
    key=trial.digest()
    errors=[]
    for name,field in (("turn",tables["turn"]),("reserve",np.zeros((66,18),np.int64)),
                       ("alarm",tables["clinc"]),("clinc",tables["clinc"].astype("f4")),
                       ("clinc",np.full_like(tables["clinc"],13))):
        try:
            h.install(trial,name,field)
        except ValueError as ex:
            errors.append(str(ex))
        else:
            raise ValueError("invalid write accepted")
    need(key==trial.digest(),"rejected write")
    return errors


def run(weights):
    t=monotonic_ns()
    origin={name:file_hash(h.ROOT/name) for name in INPUTS}
    tables=h.roles()
    previous=independent(weights,tables)
    blank=h.empty(weights)
    ref=h.frozen("turn_resolve_physical.json")["act"]
    need(blank.ref==ref,"template ACT")
    snaps={}
    observe(blank,"blank",{},snaps)
    parent=h.fork(blank)
    present={}
    for k in OLD:
        h.install(parent,k,tables[k])
        present[k]=tables[k]
        _,before=observe(parent,"add_"+k,present,snaps)
    binding=original_turn_binding(parent)
    need(binding==previous["turn"]["binding"],"turn placement")
    a,b=h.fork(parent),h.fork(parent)
    h.install(a,"draft",tables["draft"])
    normal,latent=observe(a,"child",tables,snaps)
    measured=pft.field(a,latent,normal)
    need(original_turn_binding(a)==binding,"unchanged turn rows")
    old_field=latent[:,749:1017]
    need(np.array_equal(old_field,before[:,749:1017]) and np.array_equal(latent[:,-7:],before[:,-7:]),
         "raw named fields")
    impact=dict(unprotected_changed=int(np.count_nonzero(latent[:,:77]!=before[:,:77])),
        unprotected_total=int(latent[:,:77].size),max_unprotected=float(abs(latent[:,:77]-before[:,:77]).max()),
        simultaneous=int(np.count_nonzero(np.stack([normal[:,lo:hi].any(axis=1)
            for k,(n,lo,hi) in h.PLANS.items() if k!="reserve"]).sum(axis=0)>1)))
    stricter=dict(tables,draft=h.slot_rows(True))
    h.install(b,"draft",stricter["draft"])
    variant,_=observe(b,"sibling",stricter,snaps)
    drafts=compare_drafts(normal,variant)
    deltas=dict(parent_to_child=changed(parent,a,"draft"),parent_to_sibling=changed(parent,b,"draft"),
                between=changed(a,b,"draft"))
    # Each order is a physical assembly; matrix equality is checked for all. The reverse is also read in full.
    copy=h.fork(blank)
    perms=[]
    for order in permutations(h.NAMES):
        copy.writable.fill(0)
        for name in order:
            h.install(copy,name,tables[name])
        need(raw(copy.w[h.TENSOR])==snaps["child"]["block"],"assembly order")
        perms.append(order)
    need(perms[-1]==tuple(reversed(h.NAMES)),"reverse")
    observe(copy,"reverse",tables,snaps)
    copy.writable.fill(0)
    observe(copy,"reset",{},snaps)
    h.extract(a.writable,"draft").fill(0)
    observe(a,"undo",present,snaps)
    h.install(a,"draft",tables["draft"])
    observe(a,"replay",tables,snaps)
    observe(parent,"parent_after",present,snaps)
    observe(b,"sibling_after",stricter,snaps)
    # Strictly local, isolated intervention. A common shift in one 38-score row is invisible to softmax.
    shifted=h.fork(a)
    h.extract(shifted.writable,"turn")[0]+=1
    alternative=dict(tables,turn=tables["turn"].copy())
    alternative["turn"][0]+=1
    altered,_=observe(shifted,"shift",alternative,snaps)
    contrast=pft.shift(normal,altered)
    need(contrast["changed"]==changed(a,shifted,"turn"),"shift footprint")
    need(a.digest()==snaps["child"]["model"] and b.digest()==snaps["sibling"]["model"]
         and parent.digest()==snaps["add_alarm"]["model"],"final physical isolation")
    for names in (("blank","reset"),("add_alarm","parent_after","undo"),("child","reverse","replay"),
                  ("sibling","sibling_after")):
        need(all(snaps[k]==snaps[names[0]] for k in names),"exact rollback")
    for i,k in enumerate(OLD):
        for key in ["add_"+j for j in OLD[i:]]+["child","sibling","reverse"]:
            need(snaps[key]["roles"][k]==snaps["add_"+k]["roles"][k],"prefix invariant")
    errors=negative(blank,tables)
    need(all(file_hash(h.ROOT/name)==expected for name,expected in origin.items()),"source pins")
    scale=h.frozen("scale_results.json")["scales"][h.SCALE]
    return dict(schema="hia.child.v1",pins=origin,code={k:file_hash(HERE/k) for k in
                ("hia_child.py","hia_child_eval.py","hia_child_pft.py")},scale=h.SCALE,layers=24,width=1024,
                weights=scale["parameters"],weight_bytes=scale["parameter_bytes"],origin=scale["ordered_f32_sha256"],
                act_template=blank.origin,act=ref,layout=h.layout(),standalone=previous,records=snaps,
                impact=impact,edits=deltas,permutations=len(perms),order_digest=cases.fp(perms),field=measured,
                shift=contrast,draft=drafts,rejected=errors,sweeps=len(snaps),positions=h.HEIGHT*h.WIDTH,
                private_matrix_bytes=int(a.w[h.TENSOR].nbytes),python=sys.version.split()[0],numpy=np.__version__,
                elapsed_ns=monotonic_ns()-t,real_dialogues=0,device_actions=0,production=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
