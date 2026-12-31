"""All SQA projections as an isolated side readout from the same first-block response over the official full renewal stem, CPU only."""
from pathlib import Path
import os,sys,json,time,base64
os.environ['CUDA_VISIBLE_DEVICES']=''
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from openpi_full import tables as old_ports
from span_isolated import *
torch.set_num_threads(2)
LOCK={"initial_weights.json":"254bc97c682e9fbe025bf4385ded9bceec8a20bbf150efdaad5d443ec4309fa8","bounded/g1_weights.json":"c96728e61e70e809c908db6629a6d5701c63f31e00797eb0a144a6115cac131b","bounded/g2_weights.json":"a98728aec530776d24d7ca4946a4f4a2a360bf5dfb704fad1db86dc5189608be","bounded/g3_weights.json":"b3563da8bca6f4880837382acda46f07e618b1b463d410833fdcd76d439bcb2d","bounded/g4_weights.json":"3a1f51593eed91489a3d577526693e34a44e2027ae6b552b5c8545a0f4b0b610","bounded/g5_weights.json":"f32e836c0edb28871df45addfe7c16f338e627d52630a609659a2e8b1f1acee8","bounded/g6_weights.json":"cc7c07ee7ac3f15797204011edfb7b73906341527b15dff197ea129d94f14baf","strict/g1_weights.json":"a971bed8f929714f367853509009d0eaf2ac25b4315f9731e2a454c4692fe5a9"}
LOCK['typed1_typed_weights.json']='256eb57915b3d3c85ba51d61adf32b5c372ed8c9e5991aa6969053b775995d5d'
LOCK["typed2_weights.json"]='8c195d534dfa5ab2decaeeb810da7fa608db62213ee8684e4d789a4e044be08c'
LOCK["safe/v1_weights.json"]='71748ab422c3d230feaff61da1827f6444f870355ab2fb04d128af0c747c2787'
LOCK["cross/x1_weights.json"]='d11014ec87869b194bd0df5658f9318fafe3d259aeff172e34d627dadbfc35c0'
PARENT={"0.1B":"78369c5081f234a567cc92b0278d08b66e785457ca01e64e6a7e95bb360916f7","0.5B":"57c0c1bd9359061151ad0929553d7c4305a91b3b799fb5e6630f102a36f8e159","1B":"676f23d789ff2b13b3a931da5ffeca6ff59f2160d1399c75f28ee7a3f0711782"}
def specifications(size,directory):
    depth=str(lex.SPECS[size][1])
    base=None;columns=[];versions=[];memo={}
    for name,h in LOCK.items():
        b=(directory/name).read_bytes()
        check(digest(b)==h,'readout file')
        v=json.loads(b)
        w=v['weights']
        if base is None:base=list(w)
        check((list(w)==base and len(w)==7)or(name in list(LOCK)[8:]and len(w)==8),'names')
        selected=[]
        for key,row in w.items():
            z=(key,tuple(row))
            if z not in memo:
                values=np.asarray(v['fields'][depth][key],dtype='<f4')
                check(values.shape==(41,)and np.isfinite(values).all(),'projection')
                b=values.tobytes()
                memo[z]=len(columns)
                columns.append((key,row,v['report'][depth]['fields'][key]['identity'],
                    {'readout':{depth:{'f32':base64.b64encode(b).decode(),'sha':digest(b)}}}))
            else:
                original=columns[memo[z]][3]['readout'][depth]['sha']
                check(original==digest(np.asarray(v['fields'][depth][key],dtype='<f4').tobytes()),'changed exact row')
            selected.append(memo[z])
        versions.append(selected)
    check(len(columns)==26,'unique columns')
    return columns,versions
def restore(saved):
    for group in saved[::-1]:
        for tensor,v in group:tensor.copy_(v)
@torch.inference_mode()
def run(src,official,size,patch,data,readouts):
    from joint_stem import inputs
    from joint_split import stream,read
    start=time.monotonic()
    m=Stem(src,official/size,size,patch)
    m.switch(True);depth=len(m.model.blocks)
    identity=lambda:fingerprint(m.model,m.manifest)
    init=identity()
    keep,_=activate(m.model,HERE/'lexical_head.json',size)
    weights=list(updates());ports=old_ports()
    done=[]
    for j,v in enumerate(weights):done.append(apply(m.model,depth,T+1+j,v)[0])
    saved,_=activate42(m.model,bank())
    done.append(saved)
    for j,v in enumerate(ports):done.append(apply(m.model,depth,T+8+j,v['assignment'])[0])
    parent=identity()
    check(parent==PARENT[size],'parent')
    z,_,_=inputs(data)
    aud=stream(z,m.spec['calibration'])
    columns,versions=specifications(size,readouts)
    x=torch.from_numpy(syn.seq(lex.masks()))
    sample=np.arange(64)*65;probe=x[sample]
    tests=[probe,torch.cat((aud[:64],probe),dim=1),torch.cat((probe,aud[:64]),dim=1)]
    def summarize(q):
        def flat(a):return a.contiguous().view(-1)
        return dict(hidden=flat(q['hidden']),heads=torch.cat([flat(q['heads'][k])for k in sorted(q['heads'])]),
            state=torch.cat([flat(z) for pair in q['state']for z in pair]))
    def observe():
        h=torch.cat([m.forward(m.model,t)['hidden']for t in aud.split(40)])
        s=torch.stack([m.classify(read(h),a)for a in ARM])
        return h,s,[summarize(m.forward(m.model,t))for t in tests]
    prior,scores,baseline=observe()
    W=torch.zeros((len(columns),m.model.config.width),dtype=torch.float32)
    for j,(_,_,_,v)in enumerate(columns):
        record=v['readout'][str(depth)];b=base64.b64decode(record['f32'],validate=True)
        check(digest(b)==record['sha'],'field')
        W[j,LO:HI]=torch.from_numpy(np.frombuffer(b,dtype='<f4').copy())
    # An actual frozen matrix held separately. No changes to the block output argument.
    tap=torch.nn.Linear(m.model.config.width,len(columns),bias=False,device='meta')
    tap.weight=torch.nn.Parameter(W,requires_grad=False)
    stamp=lambda:digest(tap.weight.detach().contiguous().numpy().tobytes())
    w0=stamp()
    side={}
    def grab(mod,args):
        side['y']=tap(args[0])*float(depth**-.5)
    hook=m.model.blocks[0].out.register_forward_pre_hook(grab)
    try:
        after,pred,current=observe()
        compare=[{k:[a[k].numel(),int((a[k]!=b[k]).sum())]for k in a}for a,b in zip(baseline,current,strict=True)]
        hidden_changes=int((prior!=after).sum());av_changes=int((scores!=pred).sum())
        def forward(t,cache=None):
            side.clear()
            r=m.forward(m.model,t,cache)
            return side.pop('y')[:,-1].clone(),r['state']
        tick=time.monotonic()
        y=torch.cat([forward(t)[0]for t in x.split(64)]).numpy()
        elapsed=time.monotonic()-tick
        md=forward(probe[:,:2])[1]
        resume=forward(probe[:,2:],md)[0].numpy()
        erased=forward(probe[:,2:])[0].numpy()
        ideal=((np.arange(4096)[:,None]>>np.arange(12))&1)@np.array([c[1]for c in columns]).T
        got=np.rint(y).astype('<i2')
        check(np.isfinite(y).all(),'finite')
        compiled=[digest(json.dumps(v.tolist(),separators=(',',':')).encode())for v in got.T]
        matches=[d==r[2]for d,r in zip(compiled,columns,strict=True)]
        check(stamp()==w0 and identity()==parent,'no writes')
    finally:
        hook.remove()
    side.clear()
    cleared=m.forward(m.model,probe)
    check(not side and all(torch.equal(v,baseline[0][k])for k,v in summarize(cleared).items()),'removed')
    # Same tensor, deliberately feed through the original hidden path as a negative control.
    staged=[]
    for j,(_,_,_,v)in enumerate(columns):staged.append(apply(m.model,depth,T+15+j,v)[0])
    active=identity()
    inside,values,changed=observe()
    drift=[{k:int((a[k]!=b[k]).sum())for k in a}for a,b in zip(baseline,changed,strict=True)]
    main=m.forward(m.model,probe)['hidden']
    dense_miss=int((np.rint(main[:,-1,T+15:T+41].numpy())!=ideal[sample]).sum())
    restore(staged);undo=identity()==parent
    restore(done)
    for k,row in sites(m.model):row.copy_(keep[k])
    check(identity()==init,'rollback')
    m.switch(False)
    return dict(sha=digest(Path(__file__).read_bytes()),size=size,torch=str(torch.__version__),cpu=True,
      threads=torch.get_num_threads(),parent=parent,active=active,restored=init,undo=undo,n=len(x),
      tap=w0,shape=list(W.shape),nonzero=int(W.count_nonzero()),versions=versions,columns=compiled,
      old_hidden_compared=prior.numel(),old_hidden_changes=hidden_changes,old_av_compared=scores.numel(),
      old_av_changes=av_changes,mixed_compare=compare,matches=matches,errors=(ideal!=got).sum(0).tolist(),
      max_abs=np.max(np.abs(y-ideal),axis=0).tolist(),grid_s=elapsed,total_s=time.monotonic()-start,
      resumed_errors=(np.rint(resume)!=ideal[sample]).sum(0).tolist(),
      erased_errors=(np.rint(erased)!=ideal[sample]).sum(0).tolist(),
      inline_drift=drift,inline_av_changes=int((scores!=values).sum()),
      inline_hidden_changes=int((prior!=inside).sum()),inline_sample_errors=dense_miss)
if __name__=='__main__':
    a,b,c,d,e,f=sys.argv[1:]
    q=run(Path(a),Path(b),c,Path(d),Path(e),Path(f))
    print(json.dumps(q,sort_keys=True,indent=1),flush=True)
    check(q['undo']and all(q['matches'])and not any(q['errors']+q['resumed_errors'])and
      not q['old_av_changes']and not q['old_hidden_changes']and
      not any(v[1]for row in q['mixed_compare']for v in row.values()),'isolated')
