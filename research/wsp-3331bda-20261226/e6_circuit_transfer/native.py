"""Replay each in-memory owned copy using the archived actor and TRAIN graph."""
from foundation import *

RELEASED={"B17":["1ef8203fbad345b451456f75d5ba6f984df6901daf23a0972a3d2cd18e5b443f","4b101b948269138b663d145dd2495199700d75b6d19d2696b7eec64a2b187d84"],"E6":["338ecb3f7d4c5f2b89dfe7680a48ca36bd63a601dffb845c9f9868cf940c746c","6c4df5a367875f48f5bea1771f7315db1e7111460145ea07a9f722360b543b9a"],"Q46":["25c15fc292d18aab50332286574c713157e26e0dee68c063867dcb602c7531e5","b998c67b4edbc589ac6851827f4835336ebcee10e06035f6f10da8c533d0830f"],"sum":["b77c1767c8951ff1edd32b931e05a0cbb767f5f5ddceba424f83e7c71cbf5e32","365ae94036046f296d2b2f691fcc1f16203a77429f84dfd68505124be31cbac5"]}


class Bench:
    def __init__(self,f,w):
        self.f=f;self.w=w
        self.parent_data=pack(f.parent)
        self.aparent=np.array([f.bank[key]['original']for key in f.keys])
        self.loc={k:i for i,k in enumerate(f.keys)}
        self.known={}
        self.baseline=[]

    def run(self,model,label=None):
        raw=pack(model)
        uid=digest(raw)
        # Only skip byte-identical evaluation, keeping all method labels.
        if uid in self.known:return self.known[uid]
        f=self.f;w=self.w;e=f.e
        immutable=self.parent_data
        buf=bytearray(immutable)
        try:
            buf[:]=raw
            child=json.loads(buf)
            assert pack(child)==raw
            policy=w.Policy(child)
            count=Counter()
            pmfs=[]
            parent_only=np.full(len(f.keys),-1,dtype=np.int8)
            new=0
            gaps=[]
            for i in range(128):
                k=f'{i:04d}'
                graph,o,_=w.entries[k]
                stream=e.DynamicActions('arm',policy,o['public'],o['states'],o['masks'],
                                        w.legal,w.argmax,count)
                pmf,reached=f.verify.forward(graph,stream,count)
                assert reached==set(stream.cache)
                if label in f.refs:assert pmf==e.decode_pmf(f.refs[label][k]['candidate'])
                if label=='E6':assert pmf==e.decode_pmf(f.refs['Q46'][k]['parent'])
                for j in reached:
                    p,a=stream.prediction(j)
                    key=f'{k}:physical:{j}'
                    if key in self.loc:
                        ix=self.loc[key]
                        parent_only[ix]=a
                        gaps.append(float(p['q'][a]-max(p['q'][b]for b in f.bank[key]['legal']if b!=a)))
                    else:new+=1
                pmfs.append(pmf)
            if label=='E6':
                self.baseline=pmfs
                assert np.array_equal(parent_only,self.aparent)
            assert len(self.baseline)==128
            blob=digest(pack([f.verify.encode(m) for m in pmfs]))
            if label in RELEASED:assert [uid,blob]==RELEASED[label]
            result=self.describe(pmfs,parent_only,new,gaps)
            result.update(pmf=blob,calls=count['complete_Actor_calls'])
        finally:
            buf[:]=immutable
            assert bytes(buf)==pack(f.parent)==immutable
        result['restored']=True
        self.known[uid]=result
        return result

    def compare(self,x,y):
        f=self.f
        def pooled(part):
            out=defaultdict(F)
            for pmf in part:
                for state,p in pmf.items():out[state]+=p/len(part)
            return f.verify.metrics(dict(out))
        return f.e.improvement(pooled(x),pooled(y))

    def describe(self,pmfs,a,new,gaps):
        f=self.f;w=self.w
        original=self.aparent
        changes=(a!=-1)&(a!=original)
        want=original!=f.A
        misses=int(np.sum((a!=f.A)&w.kept)+np.sum((a!=-1)&~w.kept)+new)
        diff=self.compare(self.baseline,pmfs)
        gain=[self.compare([x],[y])for x,y in zip(self.baseline,pmfs,strict=True)]
        result=dict(visited=int(np.sum(a!=-1))+new,novel=int(new),omitted=int(sum(a<0)),
            changes=int(sum(changes)),targets=int(np.sum((a==f.A)&want)),misses=misses,
            mismatch_worlds=sum(p!=w.ideal[f'{i:04d}']for i,p in enumerate(pmfs)),
            J=float(diff['J']),mean=float(diff['mean']),risk=float(diff['risk_reduction']),
            calls_saved=float(diff['calls_reduction']),worse=sum(x['J']<0 for x in gain),
            negative_mean=sum(x['mean']<0 for x in gain),
            worst=float(min(x['J']for x in gain)),mingap=min(gaps))
        for name,sl in [('cal',slice(0,64)),('transfer',slice(64,128))]:
            batch=self.compare(self.baseline[sl],pmfs[sl])
            result[name]=dict(J=float(batch['J']),worse=sum(x['J']<0 for x in gain[sl]))
        return result


def validate(f,w):
    bench=Bench(f,w)
    models={'E6':f.parent,'Q46':f.q,'B17':f.b,'sum':combo(f)}
    out={k:bench.run(m,k)for k,m in models.items()}
    print({k:[r['changes'],r['J'],r['misses']]for k,r in out.items()},flush=True)
    return bench,out


if __name__=='__main__':
    _,r=validate(*open_train())
    save('native.json',r)
