"""Two exact historical training failures plus cheaper fixed-policy validation."""
from prior import (HERE,json,tag,pins,addition,matrices,serial,singleton,solve,
                   np,certify)
from bp import propose
from capsule import verify,parent_unchanged


def cases():
    old=json.loads((HERE/'prior.json').read_text())
    assert old['total']==448 and old['old']==tag(pins())
    src=addition.source(False)
    for meta in old['hits']:
        i=meta['index']
        p=src[meta['name']][i]
        t=addition.choose((i,p))
        tree,=[z for w,z in t['plans']['path'] if tag(serial(singleton(z)))==meta['tree']]
        yield p,tree,meta


def probe():
    out=[]
    for p,tree,m in cases():
        logs={}
        parent_unchanged()
        for method in ('fixed','carry','first','direct'):
            d,summary=propose(p,tree,method,trace=True)
            detail={'training':summary}
            if d is not None:
                ok,full=certify(p,tree,d)
                passed,sparse=verify(p,tree,d)
                assert ok==passed
                assert (full.get('gap'),full['l2'])==(sparse.get('gap'),sparse['l2'])
                detail.update(ok=ok,gzip=full,packet=sparse)
            else:
                detail.update(ok=False)
            logs[method]=detail
        assert logs['fixed']['training']['reason']==m['exception']
        out.append(dict(index=m['index'],logs=logs))
        parent_unchanged()
    return out


if __name__=='__main__':
    out=probe()
    for row in out:
        print(row['index'])
        for name,t in row['logs'].items():
            print(name,t['ok'],t['training'])
    path=HERE/'failure.json'
    if path.exists():
        assert json.loads(path.read_text())==out
    else:
        with path.open('x') as f:
            json.dump(out,f,sort_keys=True,indent=2)
            f.write('\n')
