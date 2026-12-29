"""Apply the same sealed HIA routine to separately generated Rust hidden states."""
from physical import ROOT,emit,STEM,Stem,Readout,Route,sha,quantize,Q,require
import json,tempfile,sys
import numpy as np

SOURCES={
 '0.1B':'d21f08c2449d806bead30914c6085cba740aa73a0595e0362115d991edc6b504',
 '0.5B':'65c1a5e6575d1a8d4bbe021e3ebb24d02603a2b7ad8f0ed68386af02de43a6e2',
 '1B':'19bb301f41dbf8d20a65ecc7a3b90bba449bdec1c69d35c5ec73f8a287a92417'}
OWN='043edf6542c5532c946952560d7725ffaa7a36d62522c2594e46f18c748118ee'


def check_one(name,pin,comp,guard):
    model=Stem.load(STEM/'results'/name/'weights.npz')
    d=model.d
    require(model.materialize()==json.loads((STEM/'results'/name/'manifest.json').read_bytes()),'body')
    external=(ROOT/'inputs'/f'{name}.f32').read_bytes()
    require(sha(external)==pin and len(external)==32*d+16,'external fixture')
    own=(ROOT/(name+'.f32')).read_bytes()
    require(external[16*d:]==own[16*d:]==model.head[20:24].astype('<f4').tobytes(),'same head')
    h,h0=[np.frombuffer(a[:16*d],dtype='<f4').reshape(4,d) for a in (external,own)]
    X=quantize(h)
    W=quantize(model.head[20:24])
    verify=comp(np.pad(h,((0,0),(0,1)),constant_values=1),model.head)[:,5]
    rows=[]
    for frame,(x,y) in enumerate(zip(X,verify,strict=True)):
        terms=[int(b[-1])*Q+sum(int(i)*int(j) for i,j in zip(b[:-1],x,strict=True)) for b in W]
        for mask in range(16):
            rec=guard.check(terms,mask)
            require(y.tolist()==rec['raw_q24'],'raw')
            rows.append(dict(size=name,frame=frame,mask=mask,**rec))
    gap=dict(hidden=h.size,fp32_diff=int((h!=h0).sum()),max_abs=float(abs(h-h0).max()),
             q24_diff=int((X!=quantize(h0)).sum()),sha256=pin)
    return rows,gap


def run(write):
    source=(ROOT/'HIA_ROWS.json').read_bytes()
    require(sha(source)==OWN,'previous commitment')
    old=json.loads(source)
    rows=[]
    summary={}
    with tempfile.TemporaryDirectory() as td:
        guard=Route(td)
        comp=Readout(td)
        for name,pin in SOURCES.items():
            r,s=check_one(name,pin,comp,guard)
            rows.extend(r)
            summary[name]=s
    for name in SOURCES:
        x=[(a,b) for a,b in zip(old,rows,strict=True) if a['size']==name and a['mask']==0]
        require(len(x)==4,'frame count')
        values=np.asarray([a['raw_q24'] for a,b in x])-np.asarray([b['raw_q24'] for a,b in x])
        summary[name].update(unique_logit_count=values.size,logits_different=int((values!=0).sum()),
                             max_logit_delta=int(abs(values).max()))
    for a,b in zip(old,rows,strict=True):
        require((a['size'],a['frame'],a['mask'])==(b['size'],b['frame'],b['mask']),'aligned')
    raw=(json.dumps(rows,sort_keys=True,separators=(',',':'))+'\n').encode()
    emit('RUST_KEYS_HIA_ROWS.json',raw,write)
    report=dict(sizes=summary,compared=len(rows),authority='DENY_ALL',decisions_changed=sum(
        a['selected']!=b['selected'] for a,b in zip(old,rows,strict=True)),
        regenerated_hia_sha256=OWN,rust_features_hia_sha256=sha(raw))
    emit('KEYS.json',(json.dumps(report,sort_keys=True,indent=2)+'\n').encode(),write)
    print(report)


if __name__=='__main__':run(sys.argv[1:]==['--record'])
