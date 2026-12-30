"""Post-outcome ablation, same fit and query images as the registered experiment."""
from transfer import *


def bank(data,weights,output):
    lock=json.loads((HERE/"LOCK.json").read_text())
    check(lock==identity())
    d=json.loads((HERE/'RESULTS.json').read_text())
    r=[(data/n).read_bytes() for n in ('optdigits.tra','optdigits.tes')]
    check([digest(b) for b in r]==d['data_sha256'])
    x=sensor(r[0],3823)
    z=sensor(r[1],1797)
    entries=[]
    for name in ['paired_literal','paired']:
        h=PenHead.load(weights/(name+'.npz'))
        check(h.digest()==d["reads"]["literal" if name=="paired_literal" else "inherited"]["source"])
        xy,_=recover(h)
        entries.append(rasterize(xy,h.labels))
    output.mkdir(parents=True,exist_ok=True)
    runs={}
    for arm in ARMS:
        a=embed(x,arm)
        q=embed(z,arm)
        m=graph(a)
        solve=splu(m)
        out=[]
        for tag,(img,y) in zip(("literal","inherited"),entries):
            c=embed(img,arm)
            seed=probability(scores(a,c,y))
            v=solve.solve(seed).astype("<f4")
            p=readout(q,c,y,a,seed,v)
            rh=digest(v.tobytes())
            key=tag+"_"+arm
            if key in d["fields"]:
                check(rh==d['fields'][key]["field_sha256"])
                for kind,t in zip(["seed","local","graph"],p):
                    check(digest(t.argmax(1).astype('u1').tobytes())==
                          d['arms'][key+'_'+kind]['predictions'])
            if arm=='clock' and tag=='inherited':
                with (output/"inherited.f32").open("xb") as f:
                    f.write(v.tobytes())
            out.append((p,rh))
        runs[arm]=out
    target=labels(r[1],len(z))
    report={}
    ref=runs["clock"][1][0][2].argmax(1)==target
    for arm,out in runs.items():
        a,b=out[0][0],out[1][0]
        original=a[2].argmax(1)==target
        new=b[2].argmax(1)==target
        scores0={k:[int(sum(u.argmax(1)==target)),int(sum(v.argmax(1)==target))]
                 for k,u,v in zip(['direct','local','graph'],a,b)}
        report[arm]=dict(correct=scores0,delta=int(sum(new))-int(sum(original)),
           improvements=int(sum(new&~original)),regressions=int(sum(~new&original)),
           versus_clock_only=int(sum(new&~ref)),clock_only=int(sum(ref&~new)),
           field_sha256=out[1][1],confusion_inherited=np.bincount(10*target+b[2].argmax(1),
                       minlength=100).reshape(10,10).tolist())
    return dict(registered=d['threshold_pass'],posthoc=True,input_sha256=d['data_sha256'],
                arms=report)


if __name__=='__main__':
    print(json.dumps(bank(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
