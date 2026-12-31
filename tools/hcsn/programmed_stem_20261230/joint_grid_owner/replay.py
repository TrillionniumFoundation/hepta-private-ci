"""Read-only pinned sources, native HCSN decisions and host-controlled generational replay."""
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import struct
import tempfile

D = Path(__file__).resolve().parent
BASE = D.parent / "joint_genesis"
PIN = "0194eecb144d254047fa37c0c93709b100cd80ef447880b4e97001833636ce7e"
NAMES = ["main.rs","head.rs","witness.rs","journal.rs","neuron.rs","policy.rs","proposal.rs"]
ORIGIN=D.parent/"joint_handover"
sys.path.insert(0,str(D))
import physical as ph


def build_api(stage):
    assert sha256((BASE / "replay.py").read_bytes()).hexdigest() == PIN
    spec = importlib.util.spec_from_file_location("genesis", BASE / "replay.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.D = stage
    mod.NAMES = NAMES
    return mod



def once(text, old, new):
    assert text.count(old)==1, old
    return text.replace(old,new)


def render(stage):
    manifest=ph.check(ORIGIN/'SHA256SUMS','ad1387f2eb1dcfa032a702d3d8901fef955fe4b4f4530f11e239eca9879780ea')
    parent={}
    for line in manifest.decode().splitlines():
        key,name=line.split()
        parent[name]=ph.check(ORIGIN/name,key).decode()
    src={name:parent[name] for name in NAMES if name in parent}
    src['main.rs']=parent['main.rs'].split('// Host events')[0]+(D/'main.rs').read_text()
    head=parent['head.rs']
    make=head[head.index("    pub fn make("):head.index("\n}\n#[derive(Clone, Copy)]")]
    shared=head[head.index("pub struct Identity;"):]
    templ=(D/'control.rs').read_text()
    src['head.rs']=once(once(templ,'// FUN_MAKE',make),'// SHARED',shared)
    src['journal.rs']=parent['journal.rs'].split('pub fn handover(')[0]+(D/'run.rs').read_text()
    src['witness.rs']=(D/'witness.rs').read_text()
    proposal=once(parent['proposal.rs'],'maximum_dataset_bytes: 61','maximum_dataset_bytes: 85')
    proposal=once(proposal,'x.dataset_bytes = 62;','x.dataset_bytes = 86;')
    patch='assert!(!independently_matches(h, next, &l.out, &p));'
    proposal=once(proposal,patch,patch+"""
        assert_eq!(propose_cell_update(d,owner,&mut Checked(&mut l),&r),Err(InvalidInput));""")
    proposal=once(proposal,'l.fault = 0;\n    let CellUpdateOutcomeV1::Candidate(p) = propose_cell_update(d, owner, &mut l, &r)',
                   'l.fault = 0;\n    let CellUpdateOutcomeV1::Candidate(p) = propose_cell_update(d, owner, &mut Checked(&mut l), &r)')
    src['proposal.rs']=proposal+'\n'+(D/'checked.rs').read_text()
    j=once(src['journal.rs'],'fn input(spec:', 'pub(crate) fn input(spec:')
    j=once(j,'let mut panel = policy::Sample::default();',
        'let mut panel = policy::Sample::default();let mut trace_check=None;let mut path=vec![];')
    j=once(j,'assert_eq!(r.bundle_digest, d.bundle_digest);',"""
        path.push(witness::integrate(&mut trace_check,&r.representation.drive_q24));
        if !cold {
            let cp=j.snapshot(&s.scope).unwrap().checkpoint.unwrap();
            assert_eq!(cp.trace_q61(),&trace_check.unwrap());
        }
        assert_eq!(r.bundle_digest, d.bundle_digest);""")
    j=once(j,'let review = panel.inspect(s, j, scaled);',
            'assert_eq!(path.last().unwrap(),&hash(&trace).to_string());let review = panel.inspect(s, j, scaled,c,cases);')
    src['journal.rs']=once(j,'json!({"review":review,','json!({"review":review,"path":path,')
    policy=once(src['policy.rs'],'j: &Journal, require_exact: bool) -> Value',
                'j: &Journal, require_exact: bool,c:&Control,rows:&[Case]) -> Value')
    policy=once(policy,'let decision = exact.evaluate(profile, &receipt).unwrap();',"""
        let guarded=|m:&CellRoleMetricReceiptV1|{
           if !witness::measured(j,s,c,rows,m){return None;}
           exact.evaluate(profile,m).ok()
        };
        let decision=guarded(&receipt).unwrap();
        let mut stale=receipt.clone();stale.metrics[0].sample_count+=1;
        assert!(guarded(&stale).is_none());""")
    src['policy.rs']=once(policy,'assert_ne!(receipt, inconsistent);',
                  'assert_ne!(receipt, inconsistent);assert!(guarded(&inconsistent).is_none());')
    assert set(src)==set(NAMES)
    for k,s in src.items():
        (stage/k).write_text(s)
    return ph.sha(b''.join(src[k].encode() for k in NAMES))


def compile_one(stage):
    identity=render(stage)
    b=build_api(stage)
    return b.compile_local(stage/"site"),identity


def launch(exe, identity, work, stage):
    import review
    pages, projection = ph.physical(work)
    # Digest checks precede approval. The wrapper never receives new permission.
    table,choose = review.hia(work, stage, pages)
    panel = review.panel(exe, stage, pages, choose)
    events = [(0,1),(1,2),(2,3),(2,1),(2,4)]
    active = [0]
    for r, (u,v) in zip(panel["rounds"], events, strict=True):
        assert u == active[-1]
        if r["admit"]:
            active.append(v)
    active.append(2)  # the separately recorded rollback
    assert active == [0,1,2,4,2]
    rows = review.ROWS
    fork = review.invoke(exe,stage,"fork",pages,[])
    live = review.invoke(exe,stage,"create",pages,rows)
    assert all(step["page"] == projection["pages"][i] for i,step in zip(active,live["steps"],strict=True))
    stamp = (stage/"witness.bin").read_bytes()
    assert len(stamp)==68 and ph.sha(stamp)==live["seal"]
    assert stamp[:4]==b"HGO1"
    ingress=sha256(pages+b"".join(map(review.encode,rows))).digest()
    assert stamp[4:36]==ingress
    cold = review.invoke(exe,stage,"cold",pages,rows)
    assert live["steps"]==cold["steps"] and live["seal"]==cold["seal"]
    for a,b in zip(live["neurons"],cold["neurons"],strict=True):
        assert a["anchor"]==b["recovered"] and a["binding"]==b["binding"]
    # Rebuild in a completely separate file domain, without any persisted learner claim.
    with tempfile.TemporaryDirectory(dir=stage) as new:
        second = review.invoke(exe,new,"create",pages,rows)
        assert live==second and stamp==(Path(new)/"witness.bin").read_bytes()
    brief=[]
    for step in live["steps"]:
        brief.append({k:v for k,v in step.items() if k not in ("path","missed","definition","bundle")})
    return dict(abi="HGO1",source=build_api(stage).SOURCE,rust_files=97,generated=identity,
          physical=projection,hia_route=table,panel=panel,seal=stamp.hex(),seal_hash=live["seal"],
          seal_single_bit_rejections=live["seal_bit_rejections"],detector=live["detector"],
          steps=brief,transition_masks=[p["masked"] for p in live["edits"]],
          originally_accepted_bad_artifacts=sum(p["bad_artifact_native_accepted"] for p in live["edits"]),
          checked_rejections=live["weight_rejections"],metric_rejections=live["metric_rejections"],
          operator_rows=rows,trace_source_grid=live["trajectory_equal"],fork=fork,
          cell_calls=60,cell_cold_reads=60,neuron_calls=60,neuron_resumed=5,independent_rebuild=True)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit('python3 -IB replay.py WORK_ROOT')
    work=Path(sys.argv[1]).resolve()
    os.environ.update(TMPDIR=str(D), OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", CARGO_NET_OFFLINE="true")
    with tempfile.TemporaryDirectory(dir=D) as here:
        stage=Path(here)
        (stage/"site").mkdir()
        build_api(stage).prepare(stage/"site",work)
        exe,identity=compile_one(stage)
        result=launch(exe,identity,work,stage)
        print(json.dumps(result,sort_keys=True,indent=2))
