"""Verify saturation for large finite WAIT biases on either side."""
from robust import *
from paired import evaluate


def run():
    f,w=open_train()
    rows={}
    for name,m in models(f).items():
        # Hidden activations are in [-1,1]. A conservative bound below 1e6
        # for the 48-term bias-free dot is enough even at DBL_MAX.
        assert np.max(abs(head(m)[0,:48]))<1000.
        raw=pack(m)
        result=[]
        for sign in (-1,1):
            results=[]
            for magnitude in (16.,sys.float_info.max):
                buffer=bytearray(raw)
                try:
                    buffer[:]=pack(replace_bias(m,sign*magnitude))
                    data=evaluate(f,w,json.loads(buffer))
                    results.append(data)
                finally:
                    buffer[:]=raw
                    assert bytes(buffer)==pack(m)==raw
            assert results[0]==results[1]
            pmfs,chosen=results[0]
            for (i,j),a in chosen.items():
                game=w.entries[f'{i:04d}'][0]
                if game['masks'][j][1]:assert (a==1)==(sign>0)
            result.append(dict(states=len(chosen),pmf=digest(pack([f.verify.encode(p)for p in pmfs]))))
        rows[name]=result
    save_local('edges.json',rows)


if __name__=='__main__':run()
