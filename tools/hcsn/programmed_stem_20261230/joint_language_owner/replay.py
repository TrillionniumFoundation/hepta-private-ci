"""Rebuild, authorize, restart, and exercise the immutable local six-book views."""
from pathlib import Path
import json,os,sys,tempfile,subprocess

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import rust_build,exercise
from consume import generate,STEPS
from material import blob,sha,ROUTES
from state_owner import APPROVED,publish,durable


def process(stage,work,role):
    args=[sys.executable,'-IB',str(D/'material.py'),role,str(work),str(stage/'tables'/role)]
    if role=='limits':
        args=[sys.executable,'-IB',str(D/'limits.py'),str(work),str(stage/'limits')]
    return subprocess.run(args,check=True,stdout=subprocess.PIPE,timeout=360).stdout


def main(work,stage):
    binary,compiler=rust_build.build(work,stage)
    tables=stage/'tables'
    tables.mkdir()
    process(stage,work,'author')
    approval=json.loads(process(stage,work,'verify'))
    assert sha(blob(approval))==APPROVED
    publish(tables/'release.json',blob(approval))
    print('accepted',file=sys.stderr,flush=True)
    catalog=generate(stage,binary,approval)
    # Synchronize only this temporary experiment's ordinary input and archive files.
    for directory in [tables,*(stage/'archive').iterdir()]:
        for p in directory.iterdir():
            if p.is_file():
                with p.open('rb') as f:os.fsync(f.fileno())
        durable(directory)
    durable(stage/'archive')
    publish(stage/'catalog.json',blob(catalog))
    print('native archives',len(catalog['records']),file=sys.stderr,flush=True)
    proof=exercise.Test(stage).run()
    print('owner verified',file=sys.stderr,flush=True)
    details={}
    witness=[]
    samples=0
    for key,record in catalog['records'].items():
        role=record['role']
        assert role==STEPS[int(key)-1]
        baseline=approval['sources'][role]
        verified=record['proof']
        witness.append(verified)
        samples+=baseline['receipt']['count']
        details[key]=dict(role=role,rows=verified['rows'],count=baseline['receipt']['count'],
                    table=baseline['image'],definition=verified['definition'],
                    binding=verified['spike']['binding'])
    receipts=[r[3] for r in proof['observed'] if r[3] is not None]
    assert samples==164 and len(receipts)==proof['counts']['extended']
    report=dict(compiler=compiler,pinned=approval['frozen'],authorization=APPROVED,seed=approval['seed'],
        positions=approval['positions'],extra_position=95,decisions_changed=approval['sample_changes'],
        q44_rows_verified=samples+len(receipts),q44_per_row=256,
        original_cell_commits=samples,original_neuron_commits=samples,
        initial_cold_cell_receipts=samples,additional_branch_commits_per_kernel=len(receipts),
        additional_branch_cold_receipts=sum(receipts),
        activation_gate={role:x['gate'] for role,x in approval['sources'].items()},
        archived=details,combined_semantic_proof=sha(blob(witness)),authorization_granted=False,
        lifecycle=proof,ambiguity=json.loads(process(stage,work,'limits')))
    return report


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:raise SystemExit('python3 -IB replay.py WORK_ROOT')
    work=Path(sys.argv[1]).resolve()
    os.environ.update(CARGO_NET_OFFLINE='true',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',TMPDIR=str(D))
    with tempfile.TemporaryDirectory(dir=D) as path:
        result=main(work,Path(path))
    print(json.dumps(result,sort_keys=True,allow_nan=False,indent=1))
