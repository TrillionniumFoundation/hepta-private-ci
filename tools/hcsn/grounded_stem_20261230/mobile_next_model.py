"""Source-pinned 0.1B assignment and F32 Android selector. No optimizer, GPU, or labels."""
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import tempfile
from mobile_next_runtime import check

HERE=Path(__file__).resolve().parent
PARENT='e9f36dae92ae1eee229e0b84f73c7b18c2114ef0076b1097ed5241764f7884d6'
POINT='94eda27f7cb8c42fb130d91003869c87e8f617456d04122b6ba83b6ba4b014cd'
ANDROID='914a1c62b778135962c1e51da06d6406035e581d9d43755de25c4a6f659b9000'
RECEIPT='31e325f2332679fc57b1675d8ae7973bf2b464cddbeefe9840bae906a30d833e'
PINS='bb4e3cb353366277ca7cff9677110d7b78a3e994b1790f6eb16e2b3c0643f975'


def digest(raw):
    return sha256(raw).hexdigest()


def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def sources(repo):
    pins=(HERE/'mobile_next_sources.json').read_bytes()
    check(digest(pins)==PINS,'fixed source inventory')
    for key,pin in json.loads(pins).items():
        path=repo/key
        check(path.resolve().is_relative_to(repo) and digest(path.read_bytes())==pin,'source '+key)
    os.environ['HEPTA_REPO_ROOT']=str(repo)
    sys.path[:0]=[str(repo),str(repo/'tools/hcsn/grounded_stem_20261230')]
    import organ_out_cell as cell
    import pixel_policy as pixel
    import numpy as np
    cell.check_vm(repo)
    return cell,pixel,np


class Model:
    def __init__(self,repo,folder):
        self.cell,self.pixel,self.np=sources(repo.resolve())
        np=self.np
        core=self.cell.core
        p=core.r.program_for('0.1B')
        report=json.loads((self.cell.BASE/'scale_results.json').read_bytes())
        ref=report['scales']['0.1B']
        root=folder/'model'
        child=root/'0.1B'
        child.mkdir(parents=True)
        info={}
        for name,tensor in core.r.assigned(p,info,child):
            del tensor
        check(info['ordered_f32_sha256']==PARENT==ref['ordered_f32_sha256'] and
              info['parameters']==ref['parameters'],'wrong physical parent')
        # The cold loader validates a historical companion artifact but does not apply it.
        # Preserve its archived bytes independently of the new parent assignment.
        auxiliary=ref['projected']
        raw=base64.b64decode(auxiliary['ACT0_weight_then_bias_f32le_b64'],validate=True)
        check(digest(raw)==auxiliary['row_plus_bias_sha256'],'archived companion')
        np.save(child/'projected.ACT0.npy',np.frombuffer(raw,dtype='<f4'),allow_pickle=False)
        self.w,heads,self.cfg,details=core.build(root,report,'0.1B')
        row=self.w['heads.ACT.weight'][0]
        check(details['template_sha256']==POINT and not self.w['heads.ACT.bias'][0],'point template')
        row[:]=heads[core.ROLES.index('android')]
        check(core.digest(self.w,p)==ANDROID,'android specialization')
        self.receipt=self.cell.Cell(root)
        check(self.receipt.info['child']==RECEIPT,'receipt specialization')
        self.info=dict(parent=PARENT,template=POINT,android=ANDROID,receipt=RECEIPT,
                       auxiliary=digest(raw),parameters=info['parameters'],numpy=np.__version__,
                       layers=self.cfg.layers,source_sha256=PINS)

    def choose(self,screen,verb,label,disabled=False):
        np=self.np
        core=self.cell.core
        check(len(screen)==8 and verb in (2,3),'action shape')
        feature=[]
        for i,v in enumerate(screen):
            x,y,r,b=v['rect']
            check(0<=x<r<=420 and 0<=y<b<=720 and v['kind'] in ('Button','EditText'),'candidate bounds')
            node=dict(text=v['label'],clickable=v['clickable'],type=4 if v['kind']=='EditText' else 1,
                      x=(x/420,r/420),y=(y/720,b/720))
            f=self.pixel.fields((verb,self.pixel.norm(label)),node)
            feature.append((*f,0,0,0,i))
        events=np.stack([core.event('android',f) for f in feature])
        state=self.cell.dense_history(self.w,self.cfg,events[:,None])[:,0]
        head=self.w['heads.ACT.weight'][0]
        logits=state@(np.zeros_like(head) if disabled else head)
        trace=dict(features=digest(canonical(feature)),projection=digest(logits.tobytes()),events=8,hia=0)
        try:
            scores,err=core.decode(logits)
        except ValueError as e:
            check(disabled and str(e)=='outside numerical readout tolerance' and
                  not np.any(logits),'unexpected decoding error')
            return -1,dict(trace,why='zero_head')
        scores=scores.tolist()
        check(not disabled and scores==[sum(x*y for x,y in zip(f,self.pixel.WEIGHTS,strict=True))
                                        for f in feature],'score reference')
        select=self.cell.hia_action.choose
        rows=[[s] for s in scores]
        old,decoded=select(rows,[1],self.pixel.THRESHOLD,1)
        proposed,again=select(rows,[1],self.pixel.THRESHOLD,16)
        check(scores==decoded==again,'HIA projection')
        trace.update(hia=2,old=old,scores=scores,error=float(err.max()))
        if proposed<0:
            return -1,dict(trace,why='ambiguous_or_low')
        v=screen[proposed]
        gate=[feature[proposed][0],int(v['kind']==('EditText' if verb==3 else 'Button')),
              int(v['enabled']),int(v['clickable'])]
        approved,guard=select([gate],[1,1,1,1],4,1)
        check(guard==[sum(gate)],'HIA field gate')
        trace.update(hia=3,gate=gate)
        if approved!=0:
            return -1,dict(trace,why='field_gate')
        return proposed,dict(trace,why='act',index=proposed)

    def observe(self,key,actual,target,previous=None):
        event=(self.cell.observed(key,actual,target,1) if previous is None
               else self.cell.revoke(key,previous,1))
        result,proof=self.receipt.forward([event])
        expected=(*key,1,1 if actual==target else 2) if previous is None else (*key,2,3)
        check(result==[expected],'physical acknowledgement')
        return result[0],dict(state=result[0],projection=proof['physical_sha256'])


if __name__=='__main__':
    from mobile_next_runtime import offline
    offline()
    with tempfile.TemporaryDirectory(prefix='mobile-next-') as d:
        m=Model(Path(sys.argv[1]),Path(d))
        print(json.dumps(m.info,sort_keys=True),flush=True)
        nodes=[dict(kind='EditText' if i<6 else 'Button',label=s,enabled=i!=7,clickable=True,
                    rect=[0,60*i,90,60*i+55]) for i,s in enumerate('Axe Pine Elm Cedar Birch Oak Save Undo'.split())]
        check(m.choose(nodes,3,'Cedar')[0]==3 and m.choose(nodes,2,'Undo')[0]==-1,'readout probe')
        print(m.observe((1,1,1),7,7))
