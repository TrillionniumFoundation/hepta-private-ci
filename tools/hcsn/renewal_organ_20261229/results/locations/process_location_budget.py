"""Read-only matched candidate-count control and synthetic blind I/O test."""
from process_locations_eval import *
from process_location_blind import forward,run as dispatch
import tempfile
def run_control(path):
    b=path.read_bytes()
    check(sha(b)==LOCK and sha(Path(__file__).with_name('process_locations.py').read_bytes())==WEIGHT,'version')
    stats=defaultdict(Counter);counts=Counter()
    for raw in b.splitlines():
        r=json.loads(raw);base=visible(r);f=LocationField(base)
        old=[list(legacy.places(s))for s in map(canon,f.ss)]
        for j,seq in enumerate(r['states']):
            for t,y in enumerate(map(canon,seq[1:]),1):
                for scope in SCOPES:
                    pool=[c.value for c in f.ranked(j,t,scope)]
                    other=legacy_values(old,t,scope);n=min(len(pool),len(other))
                    if scope=='prefix':
                        counts['post']+=1;counts['new']+=len(pool);counts['old']+=len(other)
                        counts['cap5']+=min(5,len(pool));counts['matched']+=n
                    if y in ('-','?'):continue
                    a,b1=pool[:n],other[:n]
                    c=stats[scope]
                    c['n']+=1;c['budget']+=n;c['empty']+=n==0
                    c['new']+=y in a;c['old']+=y in b1
                    c['gain']+=y in a and y not in b1;c['loss']+=y not in a and y in b1
                    c['new5']+=y in pool[:5];c['old5']+=y in other[:5]
                    c['new1']+=y in pool[:1];c['old1']+=y in other[:1]
    tests=Counter()
    d=dict(participants=['marble','cart'],sentence_texts=['The marble rests on the shelf.','A cart arrives.','It enters the yard.'])
    p=forward(d)
    for t in range(1,4):
        x=forward(dict(d,sentence_texts=d['sentence_texts'][:t]))
        for k,v in p.items():
            for q,z in zip(x[k],v):
                check(q==z[:len(q)],'prefix')
                tests['prefix']+=1
    with tempfile.TemporaryDirectory()as tmp:
        parent=Path(tmp)
        raw=parent/'inputs.jsonl';data=jsonb(d)
        write(raw,data)
        out=parent/'results'
        r=dispatch(raw,sha(data),out,5)
        check(r['output']==sha((out/'predictions.jsonl').read_bytes()),'readback')
        for arg in [dict(d,states='invalid'),dict(d,answers='invalid'),dict(d,participants=[])]:
            try:forward(arg)
            except ValueError:tests['shape_reject']+=1
        try:dispatch(raw,sha(data),out,5)
        except ValueError:tests['collision_reject']+=1
        try:dispatch(raw,'0'*64,parent/'wrong',5)
        except ValueError:tests['hash_reject']+=1
    check(tests==dict(prefix=24,shape_reject=3,collision_reject=1,hash_reject=1),'gates')
    return dict(scope='training and synthetic only',blind_dry=r,tests=tests,all_post=counts,matched=stats)
if __name__=='__main__':
    os.umask(0o077)
    print(write(Path(sys.argv[2]),jsonb(run_control(Path(sys.argv[1])))))
