"""No problem ID, type, formula or answer enters this executable."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import json,base64,hashlib,zlib,re,sys,subprocess
from pathlib import Path
from roles import Roles,tok
from head import Head,D,N,OPS,sha,np
from split import pack,h
def deploy():
    spec=json.loads((D/'WEIGHTS.json').read_bytes())
    ids=json.loads((D/'CHANGES.json').read_bytes())['images']
    images={}
    for k in ['broad','guard']:
        b=zlib.decompress(base64.b64decode(spec[k],validate=True))
        assert len(b)==len(OPS)*N*128*4 and h(b)==ids[k]['sha']
        images[k]=np.frombuffer(b,dtype='<f4').reshape(len(OPS),N,128)
    return images
def forward(xs):
    assert all(type(row)==list and len(row)==2 and all(type(x)==str for x in row) for row in xs)
    weights=deploy();roles=Roles()
    heads={k:Head(v) for k,v in weights.items()}
    heads['reset']=Head(weights['guard'],True)
    arms={
      'guard':('guard',True,False),'broad':('broad',False,False),
      'bind':('broad',True,False),'weights':('guard',False,False),
      'reset':('reset',True,False),'flat':('guard',True,True),
      'body':('guard',True,False),'question':('guard',True,False),
      'first':None}
    events=[];work=[]
    for i,(b,q) in enumerate(xs):
        out={}
        for name,profile in arms.items():
            if name=='first':
                nums=[w.lstrip('0') or '0' for w in tok(b+' '+q) if w[0].isdigit()]
                chosen=nums[:2] if len(nums)>=2 and all(x.isdigit() and len(x)<=31 for x in nums[:2]) else []
                op='add' if chosen else 'stop'
                data=dict(why='first_two',n=len(nums))
            else:
                engine,guard,flat=profile
                cue=roles.choose('' if name=='question' else b,'' if name=='body' else q,flat,guard)
                chosen=cue.pair
                op,margin=heads[engine].read(cue.row,cue.col) if chosen else ('stop',0.)
                data=dict(i=cue.row,j=cue.col,why=cue.reason,n=cue.count,margin=round(margin,6))
            data['command']=[op,*chosen] if op!='stop' else []
            if data['command']:work.append(data['command'])
            out[name]=data
        events.append(out)
    r=subprocess.run(['node',str(D/'execute.mjs')],input=pack(work),stdout=subprocess.PIPE,check=True)
    receipt=json.loads(r.stdout)
    assert len(receipt['results'])==len(work)
    idx=0;positions=0;min_score=None
    for out in events:
        for data in out.values():
            data['answer']=None
            if data['command']:
                t=receipt['results'][idx];idx+=1
                if t:
                    data['answer']=t['answer']
                    positions+=t['steps'];min_score=t['min'] if min_score is None else min(min_score,t['min'])
                else:data['why']='nonintegral_or_unsupported'
    report=dict(input=h(pack(xs)),n=len(xs),roles_calls={k:obj.calls for k,obj in heads.items()},
        image=receipt['image'],attempts=len(work),decoded_digit_steps=positions,min_score=min_score,
        native=roles.calls,modes=roles.modes,theta_error=roles.error,clock=roles.clock,
        decisions=h(pack(events)),proposals=h(pack(work)))
    return dict(report=report,events=events)
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    arr=json.loads(Path(sys.argv[1]).read_bytes())
    run=forward(arr)
    with Path(sys.argv[2]).open('xb') as f:f.write(pack(run))
    print(json.dumps(run['report'],sort_keys=True,indent=1))
