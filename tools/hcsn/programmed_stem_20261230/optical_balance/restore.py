"""Recover the fixed Optdigits daughter field from graph, acquired bias and no labels."""
from balance import *

def replay(root,weights,out=None):
    ref=json.loads((HERE/'DIAGNOSTIC.json').read_text())["arms"]["inherited_clock"]
    source=(root/'optdigits.tra').read_bytes()
    check(digest(source)==json.loads((ROOT/'optical'/'RESULTS.json').read_text())['data_sha256'][0])
    x=t.embed(t.sensor(source,3823),"clock")
    points,ids=templates(weights,"inherited")
    c=t.embed(points,"clock")
    check(fingerprint(x,c,ids)==ref['keys_sha256'])
    b=np.array(ref['bias'])
    check(abs(b.sum())<1e-11)
    r=t.probability(t.scores(x,c,ids)+b)
    check(abs(r.mean(0)-.1).max()<1e-11)
    m=t.graph(x)
    v=splu(m).solve(r).astype('<f4')
    check(digest(v.tobytes())==ref['v_sha256'])
    if out:
        with out.open("xb") as f:
            f.write(v.tobytes())
    saved=np.fromfile(out or (HERE/'weights'/'balanced.f32'),dtype='<f4').reshape(3823,10)
    check(np.array_equal(saved,v))
    test=(root/'optdigits.tes').read_bytes()
    check(digest(test)==json.loads((ROOT/'optical'/'RESULTS.json').read_text())['data_sha256'][1])
    q=t.embed(t.sensor(test,1797),"clock")
    pred=predict(neighbors(q,x),t.scores(q,c,ids),b,saved).argmax(1)
    check(digest(pred.astype('u1').tobytes())==ref["graph"]["predictions"])
    print(json.dumps(dict(bias=b.tolist(),field=digest(v.tobytes()),rows=len(pred),
          prediction_digest=digest(pred.astype("u1").tobytes()),target_labels=0),indent=1,sort_keys=True))

if __name__=='__main__':
    replay(*map(Path,sys.argv[1:]))
