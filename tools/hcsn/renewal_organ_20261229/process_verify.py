"""Policy tests on training data and already sealed old tasks, with no blind process states."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from process_readout import *
from process_search import start,search
from process_diagnose import score,TRAIN
from story_scene import Scene
from story_blind import TEST
from story_weights import encode
def run(train,blind):
    b=train.read_bytes()
    require(digest(b)==TRAIN)
    z=blind.read_bytes()
    require(digest(z)==TEST)
    parent,p,e=start(ROOT/'story_admitted.json',ROOT/'lexical_head.json',ROOT/'eventfield.b64')
    child,selfaudit=search(parent,p,e)
    require(digest(encode(child))=='8e181edb4a3ec7d7d506fc74b0e542193718dfee5df96370d6cd5406a1b1961d')
    v,gate=grid(ROOT/'process_readout.json')
    direct=Parser(parent,range(4096))
    gate1=Gate(parent,p,e,v,False)
    gate2=Gate(parent,p,e,v,True)
    get=lambda m:Tracker(p,e,variant(parent,m))
    models=dict(seed=get(0),short=get(24),greedy=get(60),causal=get(31),selfedit=get(63),
                online=gate1,policy=gate2,host=Gate(parent,direct,e,v,True))
    expected=json.loads((ROOT/'story_seal.json').read_bytes())['outputs']['main']
    old=Scene(child,e,p.code,True)
    refs=[]
    for row in map(json.loads,z.splitlines()):
        stream,ids=old.encode(row['story'],row['question'])
        require(all(t[0]<21 for t in stream))
        refs.append(old.infer(row['story'],row['question'],True))
    old_digest=digest(b''.join((json.dumps(s)+'\n').encode()for s in refs))
    require(old_digest==expected)
    old_calls=e.calls
    truth=[]
    predictions={k:[]for k in models}
    checked=permuted=alias=0
    for row in map(json.loads,b.splitlines()):
        truth+=row.pop('states')
        for k,model in models.items():
            guesses=model.predict(row)
            predictions[k]+=guesses
            if k=='online':
                for name,answers in zip(row['participants'],guesses):
                    for t in range(1,len(answers)):
                        small=gate1.track(row['sentence_texts'][:t],name)
                        require(small==answers[:t+1])
                        checked+=1
            if k=='policy':
                swap={**row,'participants':row['participants'][::-1]}
                require(model.predict(swap)==guesses[::-1])
                permuted+=len(guesses)
                for name,answers in zip(row['participants'],guesses):
                    if ';'in name:
                        require(gate2.track(row['sentence_texts'],';'.join(name.split(';')[::-1]))==answers)
                        alias+=1
    require(predictions['host']==predictions['policy'])
    scores={k:score(truth,q,predictions['seed'])for k,q in predictions.items()}
    return dict(gate=gate,sha=digest(Path(__file__).read_bytes()),parent=digest((ROOT/'story_admitted.json').read_bytes()),
          selfedit=selfaudit['winner']['sha'],old_count=len(refs),old_output=old_digest,retained=True,
          host_equal=True,causal_prefixes=checked,slot_swaps=permuted,alias_swaps=alias,
          process_calls=e.calls-old_calls,scores=scores)
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
