import sys,json,collections,tempfile,hashlib,types
from pathlib import Path
root=Path(__file__).resolve().parent
src=root/'kernel.py'
blob=src.read_bytes()
assert hashlib.sha256(blob).hexdigest()=='17429e36a2ee4b43a617f55054ea5e1664e72113bda6f1e656f1c6f33662d426'
module=types.ModuleType('kernel')
module.__file__=str(src)
exec(compile(blob,str(src),'exec'),module.__dict__)
sha,build,run_tool,choose,V=module.sha,module.build,module.run_tool,module.choose,module.V
def worker(f,dst):
    counts=[0,0];logs=[];calls=collections.Counter();start=0
    def track(k,v):
        def call(*args):
            calls[k]+=1
            return v(*args)
        return call
    f={k:track(k,v) for k,v in f.items()}
    seen=0;stage='sense';prev=None;tests=0
    for line in sys.stdin:
        action,*lst=line.split();u=list(map(int,lst))
        if action.startswith('train_'):
            assert action=='train_'+stage and seen<192 and tests==0
            if stage=='sense':
                assert len(u)==1
                gap,=u
                if seen%2:assert gap==prev
                prev=gap
                st=f['perc'](gap);assert st in [0,1]
                result=[st];stage='commit'
            elif stage=='commit':
                arm,=u
                assert arm==1-seen%2
                result=[arm];stage='run'
            elif stage=='run':
                if arm:answer=run_tool(f,u)
                else:answer,=u
                assert 0<=answer<=2**32
                result=[answer];stage='observe'
            elif stage=='observe':
                candidate,target=u
                assert candidate==answer
                reward=f['learn'](answer,target,arm);assert reward>=0
                if not arm:counts[st]+=1
                seen+=1
                result=[reward-V];stage='sense'
        elif action=='sense':
            assert seen==192 and tests<24
            tests+=1
            assert counts==[48,48] and start==0
            st=f['perc'](*u);assert st in [0,1]
            result=[st];start=1
        elif action=='decide':
            assert start==1
            a=choose(f,st,counts,*u)
            result=[a];start=2 if a else 3
        elif action=='run':
            assert start==2
            result=[run_tool(f,u)];start=3
        elif action=='observe':
            assert start==3
            result=[f['learn'](*u,a)-V];start=0
        elif action=='end':
            assert start==0 and counts==[48,48] and len(logs)==192*4+24*3+12 and tests==24
            (dst/'session.json').write_text(json.dumps(dict(stats=calls,log=logs),indent=1))
            print(1,flush=True);return
        else: raise ValueError(action)
        logs.append([action,sha(line.encode()),result])
        print(' '.join(map(str,result)),flush=True)
    raise RuntimeError('unfinished')
if __name__=='__main__':
    dst=root/'event_built';dst.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as t:worker(build(Path(t),dst),dst)
