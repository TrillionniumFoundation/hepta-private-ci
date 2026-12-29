"""One isolated parent by improver intervention. Only the previous eight captures are read."""
import json,sys,tempfile,time,resource
from pathlib import Path
import numpy as np
from family import (verify,old,key,Native,SIZES,BANK,ROOT,sha,canonical,require,flow,get_stem,
                    physical_candidates,observations,optimize,design,readout,direct,Selector,count)


def freeze(path,data,replay):
    if not replay:
        with path.open('xb') as f:f.write(data)
    require(path.read_bytes()==data,'child reproducibility '+path.name)


def assign(arm,source,oldpack,folder,replay):
    require(arm in ('00','11','01','10'),'fixed arms')
    name=SIZES[int(arm[0])]
    adaptive=arm[1]=='1'
    commitments=verify()
    st,manifest=get_stem(name)
    parent=manifest['sha256']
    require(commitments[name]['source_sha256']==parent,'parent')
    x,truth,names=old.inputs(source,oldpack)
    require(list(names)==['train','validation','test'] and len(x)==136,'development split')
    dev=x[:102].copy()
    y=np.concatenate([truth['train'],truth['validation']])
    with tempfile.TemporaryDirectory() as td:
        body=Native(td)
        selector=Selector(td)
        ev,z=observations(dev)
        W,stats=physical_candidates(st,body)
        h=key(st,ev.astype('f'),body)[:,-1]
        losses=design(ev,dev,h,W,y)
        tree,details=optimize(losses,z,adaptive)
        fixed=details['base']
        choices=selector.choose(tree,z)
        used=sorted(set(tree[2:]))
        require(set(choices.tolist())==set(used),'unused weights')
        dev_value=float(losses[np.arange(len(h)),choices].mean())
        directloss=design(ev,dev,None,None,y)
        directtree,directlog=optimize(directloss,z,True)
        # Serialize the selected actual matrices before looking at retention.
        out=folder/arm
        out.mkdir(mode=0o700,parents=True,exist_ok=replay)
        matrices={}
        for i in used:
            content=W[i].astype('<f4').tobytes()
            filename='motion_%02d.f32'%i
            freeze(out/filename,content,replay)
            matrices[filename]=sha(content)
        program=dict(arm=arm,preset=name,parent=parent,original=commitments[name]['weights_sha256'],
                     tree=tree,reset_tree=fixed,weights=matrices,direct=directtree,
                     proposer_version=sha((ROOT/'family.py').read_bytes()),
                     selector=selector.meta['source'],schema='HCSN.motion.program.1')
        code=canonical(program)
        freeze(out/'program.json',code,replay)
        # Re-open the actual successor. The old two clips do not modify selection.
        child={i:np.frombuffer((out/('motion_%02d.f32'%i)).read_bytes(),'<f4').reshape(32,st.d+1) for i in used}
        ret=x[102:]
        obs,feat=observations(ret)
        k=key(st,obs.astype('f'),body)[:,-1]
        ids=selector.choose(json.loads((out/'program.json').read_bytes())['tree'],feat)
        result=flow.metrics(flow.decode(ret[:,-1],readout(k,child,ids)),truth['test'],names['test'])
        require(st.materialize()==manifest,'altered parent')
        steps=64*3+2*136*3
        require(body.report['pairs']==steps*st.layers*st.d,'body count')
        report=dict(program_sha256=sha(code),data_sha256=sha(dev.astype('<f8').tobytes()+y.astype('<f8').tobytes()),
                    arm=arm,parent=parent,preset=name,training_windows=len(dev),candidates=stats,
                    program=details,selection_cost=dev_value,selection_counts=np.bincount(choices,minlength=16).tolist(),
                    direct_program=directlog,original_loss=float(losses[:,10].mean()),retain=result,
                    dense_mac=count(st,steps,16*102+34),events=steps,selector=selector.meta,
                    body=body.report,training_steps=0,optimizer_steps=0,
                    selected_fp32_bytes=sum(W[i].nbytes for i in used))
        freeze(out/'development.json',canonical(report),replay)
        print(arm,name,tree,'reset',fixed,'direct',directtree,'mac',report['dense_mac'],
              'child',sha(code),flush=True)
        return report


if __name__=='__main__':
    assign(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3]),Path(sys.argv[4]),sys.argv[5:]==['--check'])
