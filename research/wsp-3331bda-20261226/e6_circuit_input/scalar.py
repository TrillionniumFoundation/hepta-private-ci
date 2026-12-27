"""Eight aggregate scalars. Uniform-after-noise certificate is an audit only."""
from cases import *
from subprocess import run,PIPE
import tempfile


def build(folder):
    exe=Path(folder)/'scalar'
    run(['g++','-std=c++17','-O3','-Wall','-Wextra','-Werror','-fsanitize=undefined',
         '-fno-sanitize-recover=all',str(HERE_I/'scalar.cpp'),'-o',str(exe)],check=True)
    return exe


def infer(exe,net,X,signal,sparse=True,uniform=False):
    code,kept,bits=signal
    assert (len(code)==8 if sparse else len(code)==7) and len(X)==len(code)
    assert kept.dtype==bool and code.dtype==np.int64 and np.count_nonzero(~kept)<=1
    if uniform:assert kept.all()
    limit=3 if uniform else 1
    tolerance=4 if uniform else 3
    params=[len(X),bits,limit,tolerance,int(sparse)]
    assert np.max(abs(X))<=1 and np.max(abs(joined(net)))<=1
    for alive,reading,row in zip(kept,code,X,strict=True):
        params.extend([int(alive),int(reading),*np.rint(row*2.**54).astype(np.int64)])
    params.extend(np.rint(joined(net)*2.**54).astype(np.int64).ravel())
    line=run([str(exe)],input=(' '.join(map(str,params))+'\n').encode(),stdout=PIPE,check=True)
    rows=line.stdout.decode().splitlines()
    k,n,screened,total=rows[-1].split()
    assert k=='n' and int(n)==3571*(65665 if sparse else 1)
    output=[]
    for r in rows[:-1]:
        p,a,b,j,c,m=r.split()
        assert p=='p'
        output.append(Patch((int(a),int(b)),int(j),int(c),int(m)))
    assert len(output)==min(2,int(total))
    return output,dict(all=int(n),screened=int(screened),solutions=int(total))


def record(values,index,bits):
    raw=encode(values,bits)
    pristine=Tap(raw,np.ones(len(raw),bool),bits)
    actual=contaminate([values]*4,TELEMETRY+index+(17 if len(values)==8 else 0),bits)[-1]
    return actual,pristine


if __name__=='__main__':
    cfg,_=make_parent(0)
    p,X,_=choose(cfg,8)
    with tempfile.TemporaryDirectory(dir=HERE_I)as folder:
        kernel=build(folder)
        for mode in (*SCHEMA,*OTHERS):
            current,who,truth,_=variant(cfg,0,mode)
            y=emit(cfg,p,X,who)[-1]
            a,b=record(y,0,36)
            for obs in (a,b):
                sol,s=infer(kernel,current['network'],X,obs,uniform=obs is b)
                print(mode,obs is b,s,sol==[truth],flush=True)
