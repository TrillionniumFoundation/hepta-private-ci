"""A retentive gate derived solely from previously used Spider-dev programs."""
from pathlib import Path
from collections import Counter,defaultdict
import json,hashlib,gc
import numpy as np
from r4q_ir import label,Outside,execute
from r4q_source import opened,Database
from r4q_lex import Input
from r4q_solve import Solver
from r4q_field import Field
from r3q_replay import model
from sheet_split import check,canonical,write,sha
def key(old,new):
    check(old is not None and new is not None,'activation')
    # Prefixes define nested partitions, ordered by increasing representation cost.
    simple=0
    for bit in (bool(new['e']),len(new['s'])>1,bool(new['g']),bool(new['o']),bool(new['w']),bool(old['w'])):
        simple=2*simple+int(bit)
    full=(simple*6+old['s'][0][0])*6+new['s'][0][0]
    for bit in (old['s']==new['s'],old['w']==new['w'],old['t'][0]in new['t'],new['d'],bool(new['h']),
                bool(new['l']),any(u[2]!=2 for u in old['w']),any(u[2]!=2 for u in new['w']),
                len(new['e'])>1,old['s'][0][1]==new['s'][0][1]):
        full=2*full+int(bit)
    return simple,full
def sparse(rows):
    r=np.zeros(len(rows),dtype=[('address','<u8'),('delta','<f4')])
    r['address']=[6*k for k in sorted(rows)]
    start=sha(r.tobytes())
    r['delta']=-32
    edited=sha(r.tobytes())
    r['delta']+=32
    check(start==sha(r.tobytes()),'reversible')
    return dict(before=start,after=edited,restored=start,rows=len(rows))
def calibrate(a,h):
    from r4q_predict import Adapter,guard
    check(a.split=='dev','development only')
    folder=a.run/'calibration';folder.mkdir(mode=0o700)
    head,child,switch,compiled=model(a,folder)
    field=Field(child.vm)
    source=opened(a);labels=source.labels()
    check(len(labels)==1034,'development size')
    counts=Counter();cells=[defaultdict(Counter),defaultdict(Counter)]
    for k in sorted(source.schema):
        db=Database(source,k)
        decoder=Adapter(db,head,child,switch,field)
        for row in labels:
            if row['db_id']!=k:continue
            text=row['question'];x=Input(decoder.graph,text)
            old=decoder.inherited(text)
            new=guard(x,Solver(x,field,head).construct(),old)
            try:g=label(db.info,row['sql'])
            except Outside:g=None
            before=after=False
            if g and (new==g or old==g)and execute(db,g)[0]is not None:
                before=old==g;after=new==g
            counts.update(n=1,old=before,new=after,gain=after and not before,loss=before and not after)
            if not old or not new or new==old:continue
            for grid,rowid in zip(cells,key(old,new),strict=True):
                grid[rowid].update(old=before,new=after,n=1)
        decoder.release();db.close();del db,decoder;gc.collect()
    source.close()
    probes=[];masks=[]
    for grid in cells:
        deny=sorted(k for k,v in grid.items()if v['old'])
        masks.append(deny)
        erased=sum(grid[k]['new']for k in deny)
        rescued=sum(grid[k]['old']for k in deny)
        check(rescued==counts['loss'],'retention')
        probes.append(dict(total_classes=len(grid),writes=sparse(deny),rescued=rescued,
                           lost_uplift=erased,protected=counts['new']+rescued-erased))
    check(probes[1]['protected']>=probes[0]['protected'],'refinement')
    private=write(a.run/'private_veto.json',masks[1])
    result=dict(protocol=h,private_digest=private,counts=counts,probes=probes)
    print('veto',write(a.run/'r4q_veto.json',result),counts,probes,flush=True)
    return result
class Guard:
    def __init__(self,a,h,vm):
        data=(a.run/'r4q_veto.json').read_bytes()
        check(sha(data)==a.policy,'veto seal')
        policy=json.loads(data)
        p=(a.run/'private_veto.json').read_bytes()
        check(sha(p)==policy['private_digest']and policy['protocol']==h,'private binding')
        rows=json.loads(p)
        check(policy['probes'][1]['writes']==sparse(rows),'field')
        self.deny={6*k:32 for k in rows};self.vm=vm
    def apply(self,old,new):
        if not old or not new or old==new:return new
        k=key(old,new)[1]
        ix=self.vm('address',k,0)
        check(ix==6*k,'address')
        v=self.deny.get(ix,64)
        check(self.vm('vote',0,v)==v,'vote')
        return old if v<64 else new
