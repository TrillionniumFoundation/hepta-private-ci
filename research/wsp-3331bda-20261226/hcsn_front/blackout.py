"""Output-only blindness from the one-step causal lag across layers."""
from support import *
from continuous import compare
from inverse import coordinates,rows
from catalog import grid


def assess(obs,source):
    x=np.vstack((short()[0],np.zeros(5)))
    m=run(obs,source,[x],'moments')[0]
    logits=run(obs,source,[x[:n]for n in range(1,11)],'summary')
    ref=run(obs,source,check_panel(),'summary')
    A=rows(x,m)[1][0]
    out=[]
    for c in range(4):
        ids=coordinates(c)
        a=front(source)
        v=a[ids]
        v[-3:-1]=np.logaddexp(0,v[-3:-1])
        matrix=np.column_stack((x,A[:,c]))
        # Work in linearized coefficient coordinates, leaving both gains positive.
        d=np.linalg.svd(matrix[:8],full_matrices=True)[-1][-1]
        if matrix[8]@d<0:d=-d
        h=min(1.,float(np.min(.45*v[-3:-1]/np.maximum(abs(d[-3:-1]),1e-30))))
        v+=h*d
        assert np.min(v[-3:-1])>0.
        v[-3:-1]=np.log(np.expm1(v[-3:-1]))
        a[ids]=v
        alt=replace(source,a)
        am=run(obs,alt,[x],'moments')[0]
        shifted=run(obs,alt,[x[:n]for n in range(1,11)],'summary')
        before=float(np.max(abs(logits[:9,:26]-shifted[:9,:26])))
        after=float(np.max(abs(logits[9,8:18]-shifted[9,8:18])))
        moment=float(abs(m[9,c]-am[9,c]))
        assert np.array_equal(grid(logits[:9,:26],32),grid(shifted[:9,:26],32))
        assert before<1e-11 and after>100*before and moment>1e-10
        entry=dict(cell=c,dose=h,max_first9=before,match32=True,logit_t10=after,
                   moment_t9=moment,held=compare(ref,run(obs,alt,check_panel(),'summary')))
        print(c,round(h,6),before,moment,after,entry['held']['changed'],flush=True)
        out.append(entry)
    return out


if __name__=='__main__':
    with build('observe.rs')as obs:
        report={}
        for name in PROFILES:
            print(name,flush=True)
            source=model(name)
            report[name]=assess(obs,source)
            assert model(name)==source
        save('blackout.json',report)
