"""Issue each update from the live HIA proposal, then compare the sealed outcomes."""
import sys,subprocess,json
from pathlib import Path
import numpy as np
import base64
from hashlib import sha256
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from blend_physical import frozen,read,change,need,m,embed,c,a,r,SOURCE
import nx_hia as control

def pin(p):return sha256(p.read_bytes()).hexdigest()
def replay(q,t):
    p=subprocess.run(['node',HERE/'nh_controller.cjs',q],input=json.dumps(t).encode(),
                     capture_output=True,timeout=300)
    if p.returncode:raise RuntimeError(p.stderr.decode()[-600:])
    return json.loads(p.stdout)

def run(path,child,q,p):
    parent,act=r.bind(path)
    identity=m.saved('organ_mixed_cpu.json')
    stem=frozen(child,parent,identity['compact']['digest'])
    rows=np.asarray(identity['rows'][:16],dtype='i8')
    flags=read(stem,rows)[0][0]
    need(flags[7][-4:]==[0]*4,'spare')
    initial=control.initial()
    need(initial[:7]==flags[:7] and initial[7][:-4]==flags[7][:-4],'old instructions')
    start=embed(stem,rows,[initial])
    need(start.digest()==m.saved('blend_cpu.json')['arms']['lex']['model'],'initial')
    models=[start]
    history=[]
    # No predictions on the new split are consulted before both edits are complete.
    for stage in (0,1):
        old=read(models[-1],rows)[0][0]
        proposal=control.propose(stage,old)
        need(proposal['active'] and proposal['row']==7 and 12<=proposal['col']<=15,'no admissible choice')
        j=proposal['col']-12
        need(old[7][j+12]==proposal['before'],'stale')
        nxt=change(models[-1],rows,j,proposal['before'],proposal['after'])
        need(m.diff(nxt,models[-1])==1,'scope')
        need(control.apply(old,proposal)==read(nxt,rows)[0][0],'physical commit')
        history.append(proposal)
        models.append(nxt)
    bank=[read(u,rows)[0][0] for u in models]
    # Only now open the fixed comparison table and sealed test predictions.
    reference=control.verify(weights=bank[2],parent=bank[0],first=bank[1])
    cert=m.saved('nx_seal.json')
    need(pin(p)==cert['prediction'],'dev prediction binding')
    answers=json.loads(p.read_bytes())
    groups=c.domain(parent)
    outcomes=[]
    for stage,(model,w) in enumerate(zip(models,bank,strict=True)):
        zz=replay(q,w)
        truth=[t['out'][stage] for t in answers['items']]
        need(zz['n']==cert['n']==985 and zz['panel']==cert['meta']['input'] and
             zz['inference']==sha256(json.dumps(truth,separators=(',',':')).encode()).hexdigest(),'readback output')
        need(c.digest(model,groups)==identity['protected'] and model.actions()==act,'interference')
        outcomes.append(dict(stage=stage,model=model.digest(),probe=zz))
    need(models[1].digest()==m.saved('blend_cpu.json')['arms']['target']['model'],'role result')
    working=models[-1]
    for i in (1,0):
        spec=history[i]
        working=change(working,rows,spec['col']-12,spec['after'],spec['before'])
        need(working.digest()==models[i].digest(),'inverse')
    need(embed(working,rows,[flags]).digest()==stem.digest(),'initial inverse')
    need(parent.digest()==r.PIN and stem.digest()==identity['compact']['digest'],'immutable')
    old=stem.w[c.KEY].view('<u4').ravel()
    new=models[-1].w[c.KEY].view('<u4').ravel()
    idx=np.flatnonzero(old!=new)
    region=next(z.copy() for z in m.saved('organ_capsule.json')['blocks'] if z['tensor']==c.KEY)
    need(len(idx)==4 and all(models[-1].w[t] is stem.w[t] for t in stem.w if t!=c.KEY),'four words')
    region['entries']=len(idx)
    sig=np.column_stack([idx+region['offset'],old[idx],new[idx]]).astype('<u4').tobytes()
    op=dict(origin=stem.digest(),child=models[-1].digest(),entries=len(idx),blocks=[region],
            changes=base64.b64encode(sig).decode('ascii'),sha256=sha256(sig).hexdigest())
    need(op==m.saved("nh_capsule.json"),"identical endpoint")
    SOURCE.check()
    return dict(proposals=history,reference=reference,stages=outcomes,patch=op,
                protected=identity['protected'],requests=identity['requests'],actions=act['count'],
                restoration=working.digest(),devices=0,promote=False)

if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(',',':')))
