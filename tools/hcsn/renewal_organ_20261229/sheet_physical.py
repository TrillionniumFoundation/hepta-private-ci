"""Co-resident linear readouts over the official full renewal stem, CPU only."""
from pathlib import Path
import os,sys,json,time,base64
os.environ['CUDA_VISIBLE_DEVICES']=''
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from openpi_full import tables as old_ports
from span_isolated import *
torch.set_num_threads(2)
LOCK={"initial_weights.json":"254bc97c682e9fbe025bf4385ded9bceec8a20bbf150efdaad5d443ec4309fa8","bounded/g1_weights.json":"c96728e61e70e809c908db6629a6d5701c63f31e00797eb0a144a6115cac131b","bounded/g2_weights.json":"a98728aec530776d24d7ca4946a4f4a2a360bf5dfb704fad1db86dc5189608be","bounded/g3_weights.json":"b3563da8bca6f4880837382acda46f07e618b1b463d410833fdcd76d439bcb2d","bounded/g4_weights.json":"3a1f51593eed91489a3d577526693e34a44e2027ae6b552b5c8545a0f4b0b610","bounded/g5_weights.json":"f32e836c0edb28871df45addfe7c16f338e627d52630a609659a2e8b1f1acee8","bounded/g6_weights.json":"cc7c07ee7ac3f15797204011edfb7b73906341527b15dff197ea129d94f14baf","strict/g1_weights.json":"a971bed8f929714f367853509009d0eaf2ac25b4315f9731e2a454c4692fe5a9"}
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
        check(list(w)==base and len(w)==7,'names')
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
    check(len(columns)==14,'unique columns')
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
    def av():
        hidden=torch.cat([m.forward(m.model,x)['hidden']for x in aud.split(40)])
        return hidden[:,:,:T+15].contiguous(),torch.stack([m.classify(read(hidden),a)for a in ARM])
    prior,scores=av()
    columns,versions=specifications(size,readouts)
    paths=[];counts=[]
    for j,(_,_,_,v)in enumerate(columns):
        group,k=apply(m.model,depth,T+15+j,v)
        paths.append(group);counts.append(k)
    active=identity()
    h,pred=av()
    old_slots=int((prior!=h).sum())
    old_scores=int((scores!=pred).sum())
    x=torch.from_numpy(syn.seq(lex.masks()))
    def forward(v,state=None):
        return m.forward(m.model,v,state)['hidden'][:,-1,T:T+29].clone()
    clock=time.monotonic()
    y=torch.cat([forward(t)for t in x.split(64)]).numpy()
    elapsed=time.monotonic()-clock
    take=list(range(6))+list(range(8,29))
    vals=y[:,take]
    idx=np.arange(4096)
    mat=(idx[:,None]>>np.arange(12))&1
    coefs=[v['coefficients']for v in weights+[r['assignment']for r in ports]]+[a[1]for a in columns]
    ideal=np.stack([idx]+[mat@w for w in coefs],axis=1)
    check(np.isfinite(vals).all(),'finite')
    got=np.rint(vals).astype('<i2');errors=(ideal!=got).sum(0)
    compiled=[digest(json.dumps(v.tolist(),separators=(',',':')).encode())for v in got.T[13:]]
    match=[d==r[2]for d,r in zip(compiled,columns,strict=True)]
    sample=np.arange(64)*65
    t=x[sample]
    mem=m.forward(m.model,t[:,:2])['state']
    restored=forward(t[:,2:],mem).numpy()[:,15:]
    lost=forward(t[:,2:]).numpy()[:,15:]
    stable=identity()==active
    restore(paths);undo=identity()==parent
    restore(done)
    for k,row in sites(m.model):row.copy_(keep[k])
    check(identity()==init,'rollback')
    m.switch(False)
    return dict(sha=digest(Path(__file__).read_bytes()),size=size,threads=torch.get_num_threads(),cpu=True,torch=str(torch.__version__),
      parent=parent,active=active,restored=init,per_port_changed=counts,versions=versions,
      read_stable=stable,undo=undo,old_hidden_compared=h.numel(),old_hidden_changes=old_slots,
      old_av_compared=scores.numel(),old_av_changes=old_scores,
      original=len(take)-len(columns),n=len(x),columns=compiled,matches=match,
      errors=errors.tolist(),max_abs=np.max(np.abs(vals-ideal),axis=0).tolist(),
      resumed_errors=(np.rint(restored)!=ideal[sample,13:]).sum(0).tolist(),
      erased_errors=(np.rint(lost)!=ideal[sample,13:]).sum(0).tolist(),
      grid_s=elapsed,total_s=time.monotonic()-start)
if __name__=='__main__':
    a,b,c,d,e,f=sys.argv[1:]
    q=run(Path(a),Path(b),c,Path(d),Path(e),Path(f))
    print(json.dumps(q,sort_keys=True,indent=1),flush=True)
    check(q['read_stable'] and q['undo'] and all(q['matches'])and
      not any(q['errors']+q['resumed_errors']) and not q['old_av_changes'] and not q['old_hidden_changes'],'compatibility')
