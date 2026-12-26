"""Re-execute the frozen HIA action paths. Refuse absent first user messages."""
from test import D,I,T,sys,Path,json,sha,Suite,first,GOALS,encode,compiler,predict,tempfile,np,Counter
sys.path.insert(0,str(I))
from fuse import combined
from intent import device,run,inject,SETS
from edge import BOOK

def issue(s,task,shift,utterance,weights,dec,actor,counts):
    if not utterance:
        counts['refused']+=1
        return None
    counts['accepted']+=1
    key=s.groups['test'][task]
    values={}
    x=encode(utterance).reshape(1,-1)
    a,b=[int(predict(x,w)[0]) for w in weights]
    # The simulator applies the assigned test condition before the controller sees observations.
    for arm,tag in [('base',a),('purged',b),('link',b)]:
        env=inject(s,key,SETS[s.goal(key)[0]] if shift else ())
        counts['opened']+=1
        if arm=='link':
            seq,n,_=combined(env,BOOK[tag],dec,actor)
        else:
            seq,n=device(env,GOALS[tag],actor)
        ok=int(s.score(env,key))
        extra=len(set(seq)-set(run.reference(s,key)))
        values[arm]=dict(success=ok,clean=int(ok and not extra),writes=len(seq),extra=extra,reads=n)
    return values

def main(tau,hepta):
    suite=Suite(tau)
    test=suite.groups['test']
    prior=json.loads((D/'results.json').read_bytes())
    assert all(sha((I/path).read_bytes())==h for path,h in prior['pinned'].items())
    pins=json.loads((I/'native/native.json').read_bytes())
    weights=[np.asarray(json.loads((I/k).read_bytes()),dtype='<i4') for k in ('evidence/weights.json','native/sender.json')]
    output={}
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        build=compiler(hepta,root)
        dec,decsha=build(root/'decoder.so',(I/'native/decoder.hia').read_bytes())
        actor,actsha=build(root/'merged.so',(T/'evidence/merged.hia').read_bytes())
        assert decsha==pins['decoder_sha256'] and actsha==pins['device_sha256']
        for p,h in json.loads((D/'manifest.json').read_bytes()).items():
            b=(tau/p).read_bytes()
            assert sha(b)==h
            out={}
            rows=[(test.index(d['task_id']),first(d['messages'])) for d in json.loads(b)['simulations'] if d['task_id'] in test]
            for mode in ('original','joint'):
                counts=Counter(accepted=0,refused=0,opened=0)
                a={name:Counter() for name in ('base','purged','link')}
                for task,sentence in rows:
                    val=issue(suite,task,mode=='joint',sentence,weights,dec,actor,counts)
                    if val is not None:
                        for name,v in val.items():a[name].update(v)
                exp=prior['cases'][mode]['files'][p]
                assert counts['accepted']==exp['accepted'] and counts['opened']==3*counts['accepted']
                assert counts['refused']+counts['accepted']==160
                if counts['accepted']:
                    for name,v in a.items():assert all(val==exp['decisions'][name][k] for k,val in v.items())
                else:assert counts['opened']==0
                out[mode]=dict(counts=counts,scores=a)
            output[p]=out
    return dict(files=output,action=actsha,decoder=decsha)
if __name__=='__main__':
    print(json.dumps(main(Path(sys.argv[1]),sys.argv[2]),indent=1,sort_keys=True))
