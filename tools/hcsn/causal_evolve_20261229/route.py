"""Read-only issue diagnostic. Does not apply labels, execute actions or edit weights."""
import argparse,tempfile,json
from editor import *
from data2.selection import normalize


def route(name,version,actor,raw,op):
    t=normalize(raw)
    check(t is not None,'not an eligible title')
    event=encode(t)
    marker=parse(t)[ROUTES.index(actor)]
    m,w=load_model(name)
    x,length=inputs([event])
    v=readout(m.run(x,native=op)[0],w,length,op)[0]
    folder=ROOT/'results'
    info=data(folder/(name+'_work.json'))
    p=folder/(name+'.npz')
    check(sha(p)==info['artifact'] and digest(m.head)==info['head'] and digest(w)==info['route'],'model release')
    if version=='parent':
        correction=np.zeros(4)
    else:
        with np.load(p,allow_pickle=False) as matrix:
            a=matrix[version]
            check(a.dtype==F and a.shape==(4,m.d+1) and
                  digest(a)==info['edits'][version]['sha256'],'field')
        h=m.run(np.eye(32,dtype=F)[None,None,marker],native=op)[0][0,0]
        correction=h@a.T if marker!=31 else np.zeros(4)
    out=v+correction
    return dict(arm=name+'/'+actor+'/'+version,marker=marker,events=event,
                baseline=LABELS[v.argmax()],diagnostic=LABELS[out.argmax()],
                scores=dict(zip(LABELS,out.tolist())),automatic_adoption=False,
                authority='DENY_ALL',actions=0)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('title')
    p.add_argument('--size',choices=SIZES,default='compact')
    p.add_argument('--version',choices=['parent','E0','E1','E2','pooled','reset'],default='parent')
    p.add_argument('--actor',choices=ROUTES,default='M1')
    p.add_argument('--hia',action='store_true')
    args=p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        result=route(args.size,args.version,args.actor,args.title,Native(tmp) if args.hia else None)
    print(json.dumps(result,indent=2))
