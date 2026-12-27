"""Create exact integer inputs, check discarded columns and the dynamic program."""
from source import *
import subprocess,tempfile
from collections import Counter


def jobs():
    yield '627','small',rays(False),5
    yield '627','large',rays(True),5
    for name in ('small_both','large_read','large_repair'):
        yield '10',name,newray(name),4
    for key in ('627','10'):
        for name in ('sign','submit'):
            k=(1 if key=='627' else 0)+(name=='submit')
            yield key,name,weak_ray(key,name),k


def pack(y):
    # Round to nearest, with ties to even. All errors <= one integer unit.
    return [round(U*F(z)) for z in y]


def flatten(matrix):
    return [v for row in matrix for v in row]


def group_input(X,Z,Y,targets):
    # A hypothetical column at least sqrt(j) dominates j constant columns.
    extra=[ceilroot(j*U*U) for j in range(1,6)]
    inputs=[]
    for row in X:
        inputs.extend(pack(row)+extra)
    lower=[floor(a*U) for a,b in rows_bounds(Y,Z)]
    quant=pack(flatten(Y))
    assert all(v==0 or q!=0 for v,q in zip(flatten(Y),quant,strict=True))
    inputs+=pack(flatten(Z))+pack(O[:,:48].flat)+lower+quant+[len(targets)]
    for i,k,cap,ids in targets:
        inputs.extend([i,k,floor(F(cap)*U),len(ids)]+ids)
    return inputs


def task(key,name,ray,K):
    p,t,c,*_=sample(key)
    data=reference(key)
    X,Z,hs=data
    y,b,cap=ray
    Y=array(y)
    special=[]
    if K==5:
        special=np.flatnonzero(only_one_neuron(c)<-1.e-4).tolist()
        assert max(audit['single_exact'](i,*data) for i in special)<-F(1,10000)
    rec=audit['obstruction'](c,data,name,ray,K,special)
    V=y.T@c.hidden[STATES]
    sf=((V+O)**2).sum(0)[:48]
    varying=[j for j,col in enumerate(zip(*X)) if max(col)>min(col)]
    rows=[]
    count=0
    for k in range(1,K+1):
        low=np.zeros(48) if k==1 else cap[:,k-2]
        lim=cap[:,k-1]
        skips=omitted(c.features[STATES],c.pre[STATES],y,k)*(sf+lim+R**2)[:,None]<(lim-low-1.e-5)[:,None]
        for i in range(48):
            if k==5 and i in special: continue
            ids=[int(j) for j in varying if not skips[i,j]]
            rows.append((i,k,lim[i],ids))
            count+=sum(comb(len(ids),d)for d in range(k+1))
    assert rec['supports']==count
    return rows,rec,group_input(X,Z,Y,rows)


def head(n):
    lengths=[ceilroot(k<<(2*S-14)) for k in range(6401)]
    return ' '.join(map(str,[*anchors(),*lengths,n]))+'\n'


def build(d):
    exe=Path(d)/'integer'
    subprocess.run(['g++','-std=c++17','-O3','-Wall','-Wextra','-Werror',
                    str(HERE/'integer.cpp'),'-o',str(exe)],check=True)
    return exe


def certify(exe,todo):
    output={}
    rows=[]
    entries=[]
    for key,name,ray,K in todo:
        token=key+'/'+name
        planned,rec,block=task(key,name,ray,K)
        output[token]=dict(audit=rec,excludes=K)
        if not planned:
            assert K==0
            continue
        entries.append(' '.join(map(str,block))+'\n')
        rows.append((token,planned))
    if not entries:
        return output
    header=head(len(entries))
    with tempfile.TemporaryFile(mode='w+',dir=HERE) as source:
        source.write(header)
        for item in entries:source.write(item)
        source.seek(0)
        with subprocess.Popen([str(exe)],stdin=source,stdout=subprocess.PIPE,text=True) as child:
            for gi,(token,planned) in enumerate(rows):
                checked=[]
                for i,k,cap,ids in planned:
                    line=child.stdout.readline()
                    if not line:raise RuntimeError((token,i,k,child.poll()))
                    u,a,b,n,g,p,d,s=map(int,line.split())
                    assert (gi,i,k)==(u,a,b)
                    assert n==sum(comb(len(ids),j)for j in range(k+1))
                    assert p<=g and d<=75 and s>=0
                    checked.append([i,k,n,g,p,d,s])
                    if i==47:
                        print(token,k,sum(x[3] for x in checked),file=sys.stderr,flush=True)
                assert sum(x[2] for x in checked)==output[token]['audit']['supports']
                output[token].update(rows=len(checked),boxes=sum(x[3] for x in checked),
                    max_boxes=max(x[4] for x in checked),max_depth=max(x[5] for x in checked),
                    least_grid_slack=min(x[6] for x in checked),
                    inputs=tag(entries[gi]),sealed_counts=tag(checked))
                print(token,output[token],file=sys.stderr,flush=True)
            assert child.stdout.read()=='' and child.wait()==0
    return output


def main():
    with tempfile.TemporaryDirectory(dir=HERE) as d:
        res=certify(build(d),list(jobs()))
    files=['source.py','prepare.py','integer.cpp']+[
        '../e6_minimum/'+f for f in ('audit.py','certify_lower.py','first.py','extra.py','relax.py','core.py')]
    return dict(bits=S,table=tag(head(0)),results=res,
                source={k:digest(HERE/k) for k in files})


if __name__=='__main__':
    print(json.dumps(main(),indent=2,sort_keys=True))
