"""Local malformed input, stale state and binding checks. No Office process is launched."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import json
from booking_desk import Session
from booking_desk_gate import canonical,decode,digest,grants,require,decide,lines
from booking_desk_office import offline
from booking_desk_verify import verify


def main():
    offline()
    root=Path(__file__).resolve().parent
    p=(root/'booking_desk_permits.jsonl').read_bytes()
    q=(root/'booking_desk_proposals.jsonl').read_bytes()
    t=(root/'booking_desk_results.json').read_bytes()
    official=verify(p,q,decode(t))
    require(official['saved']==[0,1,2,3] and official['cases']==28,'synthetic baseline')
    permit=[decode(r) for r in p.splitlines()]
    model=[decode(r) for r in q.splitlines()]
    approved=grants(permit)
    faults=[]
    def rejected(name,handler,*args):
        try:
            handler(*args)
        except ValueError:
            faults.append(name)
        else:
            raise ValueError('failed to reject '+name)
    for name,tweak in [('negative index',dict(row=-1)),('boolean id',dict(row=True)),
                       ('external scope',dict(scope='place_order')),('alias epoch',dict(epoch=True)),
                       ('extension',dict(stop=3)),('backdate',dict(start=-1)),
                       ('additional field',dict(action='submit'))]:
        bad=dict(permit[0],**tweak)
        rejected(name,grants,[bad])
    rejected('duplicate row',grants,permit+[permit[0]])
    rejected('duplicate key',decode,b'{"scope":"draft_only","scope":"send"}')
    rejected('float id',decode,b'{"row":0.0}')
    rejected('wrong input digest',lines,root/'booking_desk_permits.jsonl',digest(q))
    for name,key,value in [('blank venue','venue',None),('relative date','date','tomorrow'),
                            ('time overflow','time','24:00'),('month overflow','date','13-01'),
                            ('formula','venue','=1+1'),('unexpected rooms','rooms',1),
                            ('ambiguous date','date','4-1'),('impossible day','date','04-31')]:
        bad=deepcopy(permit[0])
        bad['details'][key]=value
        rejected(name,grants,[bad])
    paired=[(0,model[0]),(1,model[1])]
    mutations=0
    for i,m in paired:
        status,x=decide(i,m,approved,{},0)
        require(status=='save' and x==permit[i]['details'] and x is not approved[i]['details'],'source')
        for k in m:
            if m[k] is None:
                value=1
            elif type(m[k]) is bool:
                value=not m[k]
            elif type(m[k]) is int:
                value=m[k]+1
            else:
                value=m[k]+'x'
            altered=dict(m,**{k:value})
            require(decide(i,altered,approved,{},0)[1] is None,'slot mutation '+k)
            mutations+=1
    binding=dict(permit=digest(p),proposal=digest(q))
    with TemporaryDirectory(prefix='desk-state-') as d:
        folder=Path(d)
        a=folder/'receipt.json'
        a.write_text(canonical(dict(binding=binding,stage='active',indices=[0,1,2,3],file='orphan')))
        rejected('missing workbook',Session,folder,approved,model,binding)
        rejected('changed input pair',Session,folder,approved,model,dict(binding,proposal=digest(b'')))
        a.write_text(canonical(dict(binding=binding,stage='withdrawn',indices=[0,1],file=None)))
        rejected('dropped spent ids',Session,folder,approved,model,binding)
        a.unlink()
        (folder/'drafts.ods').write_bytes(b'unbound')
        rejected('foreign workbook',Session,folder,approved,model,binding)
    print(canonical(dict(rejected=faults,slot_mutations=mutations)))


if __name__=='__main__':
    main()
