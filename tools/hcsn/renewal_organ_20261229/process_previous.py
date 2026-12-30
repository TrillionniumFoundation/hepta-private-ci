"""Compare actual image/audio task consumers before lexical, after lexical, after both, after rollback."""
import sys,os,time,base64,json,io
from pathlib import Path
os.environ['CUDA_VISIBLE_DEVICES']=''
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from lexical_full import T,LO,HI,activate,sites
from joint_checkpoint import Stem,fingerprint,check,digest,torch,np,ARM
from process_full import READ
@torch.inference_mode()
def run(src,official,size,patch,lexical,policy,data):
    import joint_stem as joint
    from joint_split import stream,read
    started=time.monotonic()
    m=Stem(src,official/size,size,patch)
    m.switch(True)
    z,_,_=joint.inputs(data)
    seq=stream(z,m.spec['calibration'])
    check(len(seq)==120 and not seq[:,:,31].count_nonzero(),'inputs')
    def probe():
        h=torch.cat([m.forward(m.model,q)['hidden']for q in seq.split(40)])
        feat=read(h)
        logits=torch.stack([m.classify(feat,k)for k in ARM])
        check(logits.isfinite().all() and h.isfinite().all(),'nonfinite')
        choices=logits.reshape(4,len(z),2,10).argmax(3)
        buf=io.BytesIO()
        np.savez(buf,**{n:choices[k].numpy()for k,n in enumerate(ARM)})
        rec=dict(control=fingerprint(m.model,m.manifest),body=digest(h[:,:,:T].contiguous().numpy().tobytes()),
             scores=digest(logits.numpy().tobytes()),choices=digest(buf.getvalue()),
             first_pair_nonzero=int(feat[:,T:T+2].count_nonzero()))
        return rec,logits,choices
    base,v,q=probe()
    check(base['choices']=='b1523605c6fd318c2e48c6553c870f6c6e0ea02aa468ede2289694a1bf7a32c2','reference choices')
    def compare():
        rec,trial,path=probe()
        rec.update(changed=int((path!=q).sum()),score_changes=int((trial!=v).sum()),
            max_difference=float((trial-v).abs().max()),early_same=base['body']==rec['body'])
        return rec
    saved,count=activate(m.model,lexical,size)
    word=compare()
    check(digest(policy.read_bytes())=='9c08ea931e4ad0a9ce990460317c9d0b227d78f1eb790d6828f083b3dff9ddae','gate')
    g=json.loads(policy.read_bytes())['readout'][str(len(m.model.blocks))]
    out=torch.from_numpy(np.frombuffer(base64.b64decode(g['f32'],validate=True),dtype='<f4').copy())
    rows=[]
    for i,b in enumerate(m.model.blocks):
        for row in [b.out.weight[READ],b.out.bias[READ:READ+1]]:
            rows.append((row,row.clone()))
            row.zero_()
        if i==0:b.out.weight[READ,LO:HI]=out
    both=compare()
    for row,val in rows:row.copy_(val)
    check(fingerprint(m.model,m.manifest)==word['control'],'undo gate')
    for name,row in sites(m.model):row.copy_(saved[name])
    undo=compare()
    check(undo['control']==base['control'] and undo['scores']==base['scores'],'rollback')
    m.switch(False)
    return dict(program=digest(Path(__file__).read_bytes()),size=size,items=len(z),n=int(q.numel()),scores=int(v.numel()),
                features=digest(z.tobytes()),heads=list(ARM),base=base,word=word,both=both,restored=undo,
                score_ports=[int(m.pages[k][0][:,T:T+2].count_nonzero())for k in ARM],gpu=False,
                lexical=digest(lexical.read_bytes()),head=digest(policy.read_bytes()),seconds=time.monotonic()-started)
if __name__=='__main__':
    src,official,size,patch,word,gate,data=sys.argv[1:]
    print(json.dumps(run(Path(src),Path(official),size,Path(patch),Path(word),Path(gate),Path(data)),indent=1,sort_keys=True))
