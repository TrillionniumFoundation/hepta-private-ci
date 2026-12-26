"""Use only the signed-off parent bytes and the named group packages requested by a phase."""
from prepare import *
import base64

def read_json(name):
    return json.loads((MATCH/(name+'.json')).read_text())

def models(args):
    f=Files(args.archive,args.index)
    p=npz(f.get(BASE+'model.npz'))
    assert canonical(p)==PARENT
    wire=bytes.fromhex(json.loads((SCAN_PACKAGE/'recipes.json').read_text())['picks_257'])
    t=unpack(p,wire)
    desc=read_json('preparation')
    m=modeldict(p,t)
    assert {k:canonical(v) for k,v in m.items()}==desc['models']
    return m

class Material:
    def __init__(self,work,names):
        self.names=tuple(names)
        self.arrays={}
        self.hs={}
        desc=read_json('preparation')
        for key in names:
            with np.load(work/(key+'.npz'),allow_pickle=False) as fp:a={k:fp[k] for k in fp.files}
            assert canonical(a)==desc['groups'][key]['digest']
            if key in ('devold','trainold'):assert np.array_equal(a['target'],a['oldref'])
            self.arrays[key]=a
            for origin in (['raw'] if key.endswith('old') else ['raw','edited']):
                stamp=key+'_'+origin
                path=work/(stamp+'.npy')
                assert file_sha(path)==desc['blocks'][stamp]
                H=np.load(path,mmap_mode='r',allow_pickle=False)
                assert H.shape==(len(a['ids']),48,128)
                self.hs[key,origin]=H
        ids=np.concatenate([v['ids'] for v in self.arrays.values()])
        assert len(set(ids))==len(ids)
    def data(self,key,start):
        origin='raw' if start=='raw' or key.endswith('old') else 'edited'
        return self.hs[key,origin],self.arrays[key]['target']

    def train(self,start):
        assert set(self.names)=={'trainold','trainnew','devold','devnew'}
        a,b=[self.data(k,start) for k in ('trainold','trainnew')]
        n=sum(v[1].size for v in (a,b))
        X=np.ones((n,129))
        X[:a[1].size,:128]=a[0].reshape(-1,128)
        X[a[1].size:,:128]=b[0].reshape(-1,128)
        y=np.concatenate((a[1],b[1])).ravel().astype('i8')
        return X,y

def assess(H,y,W,ref=None):
    output=[]
    for i in range(0,len(y),384):
        h=H[i:i+384].reshape(-1,128)
        p=score(h,W).astype('f4').argmax(1).reshape(-1,48)
        output.append(p.astype('u1'))
    pred=np.vstack(output)
    wrong=pred!=y
    r=dict(n=len(y),correct=int((~wrong.any(1)).sum()),slots=int(wrong.sum()))
    if ref is not None:
        r['changed']=int((ref!=pred).sum())
        r['rows_changed']=int((ref!=pred).any(1).sum())
    return r,pred

def packed(W):
    return base64.b64encode(np.ascontiguousarray(W,dtype='<f4').tobytes()).decode()
def decoded(text):
    return np.frombuffer(base64.b64decode(text,validate=True),dtype='<f4').reshape(7,129).astype('f8')
