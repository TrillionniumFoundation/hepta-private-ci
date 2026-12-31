"""Replay frozen g6 with independent memory cells. No keys or individual outputs are read here."""
from pathlib import Path
import sys,subprocess
sys.path.insert(0,str(Path(__file__).resolve().parent))
from memory_relay import Relay,family,BASE,json,sha

PINS=[["train","79ac61326e8dfecbf8127e2b29e40f847f0d110245f369bd3873c6b900df50c2","650853a853472114838d4c3eb182a10d503e86e898868a5724b342f50c9b479e",4257,12276],["dev","0772e1fd72b93e7f9180414b37c45657e888174d740aa99177f85ca7c4c235cb","e1f09928ec30641a1376560b7c4216e0ecab3230fecbd1407eebf13c1a9d5d08",784,2265],["test","151b5591f376a52441417b755a463bc26702d56f4a3f2834e310392ec72f514f","e6c72f065f8b8ee83f3ecd7c45482927196620f6d6e016ace1c55cb429cd6950",1025,3012]]
def execute(source,library,model,*paths,cached=True):
    _,native,models=family(source,library)
    readers=[Relay(models[key],native,key=='column',cached)for key in ('row','column')]
    args=['node',BASE/'lease_panel.cjs',Path(model).resolve()]
    for path,(_,digest,*_)in zip(paths,PINS,strict=True):args.extend([path,digest])
    record=[];stats=[reads.stats()for reads in readers];prev=0
    with subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE)as sub:
        try:
            for panel,(_,_,expected,count,n)in enumerate(PINS):
                sessions=0;lanes=[[],[]]
                for _ in range(n):
                    bits=json.loads(sub.stdout.readline())
                    assert type(bits)is list and len(bits)==3 and bits[2]in [0,1]
                    if bits[2]:
                        sessions+=1
                        lanes=[[r.initial]*len(b)for r,b in zip(readers,bits[:2],strict=True)]
                    out=bytearray()
                    for r,states,packet in zip(readers,lanes,bits[:2],strict=True):
                        assert len(states)==len(packet)>0
                        for j,b in enumerate(packet):
                            states[j],val=r.push(states[j],b)
                            out.append(val)
                    sub.stdin.write(out);sub.stdin.flush()
                item=json.loads(sub.stdout.readline())
                assert sessions==count and item['sessions']==count and item['turns']==n
                assert item['predictions']==expected
                latest=[r.stats()for r in readers]
                item['memory']=[{k:b[k]-a[k]for k in b}for a,b in zip(stats,latest)]
                item['hia_calls']=native.calls-prev;prev=native.calls
                item['panel']=PINS[panel][0]
                record.append(item);stats=latest
            assert not sub.stdout.read()and sub.wait()==0
        except BaseException:
            sub.kill();raise
    return dict(prefixes_shared_across_panels=cached,row=readers[0].stats(),column=readers[1].stats(),
                results=record,native=native.calls,program=sha((BASE/'lease_panel.cjs').read_bytes()))
if __name__=='__main__':
    cold=sys.argv[-1]=='--cold'
    print(json.dumps(execute(*sys.argv[1:-1 if cold else None],cached=not cold),sort_keys=True,indent=1))

