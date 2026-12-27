"""Audit two branches for a joint count across input and output tensors."""
from sharpen import *


def collect(exe):
    blocks=[]
    plans=[]
    output={}
    for key in ('627','10'):
        score={}
        for far in (False,True):
            name='large' if far else 'small'
            result,groups=full_group(key,far)
            for dense,rows,text in groups:
                blocks.append(text)
                plans.append((key,name,dense,rows))
            score[name]=result
        output[key]=dict(branches=score,minimum=max(0,min(t['minimum'] for t in score.values())))
    prefix=header(len(blocks))
    with tempfile.TemporaryFile(mode='w+',dir=HERE) as source:
        source.write(prefix)
        for b in blocks:
            source.write(b)
        source.seek(0)
        with subprocess.Popen([str(exe)],stdin=source,stdout=subprocess.PIPE,text=True) as child:
            for idx,(key,label,dense,rows) in enumerate(plans):
                report=output[key]['branches'][label]
                mode='tail' if dense else 'enumerated'
                seen=[]
                for i,k,cap,ids in rows:
                    line=child.stdout.readline()
                    if not line:raise RuntimeError((key,label,dense,i,k,child.poll()))
                    group_id,unit,degree,n,g,peak,depth,s=map(int,line.split())
                    assert (idx,i,k)==(group_id,unit,degree)
                    assert n==(1 if dense else sum(comb(len(ids),j)for j in range(k+1)))
                    assert g>=peak and depth<=75 and s>=0
                    seen.append([i,k,n,g,peak,depth,s])
                assert len(seen)==48*(1 if dense else report['cutoff']-1)
                report[mode]=dict(supports=sum(t[2]for t in seen),boxes=sum(t[3]for t in seen),
                    max_boxes=max(t[4]for t in seen),max_depth=max(t[5]for t in seen),
                    slack_grid=min(t[6]for t in seen),input=tag(blocks[idx]),counts=tag(seen))
                print(key,label,mode,report['minimum'],report[mode]['boxes'],file=sys.stderr,flush=True)
            assert child.stdout.read()=='' and child.wait()==0
    return dict(results=output,prologue=tag(prefix),kernel=tag(enhanced()),
                source={f:digest(HERE/f) for f in ('integer.cpp','cardinality.py','sharpen.py','source.py',
                         'prepare.py','total.py','lower.json')})


if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=HERE) as folder:
        print(json.dumps(collect(executable(folder)),sort_keys=True,indent=2,allow_nan=False))
