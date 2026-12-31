"""One original HIA VM call per state/event, and again per trajectory step."""
from itertools import product
import json,sys,time
from pathlib import Path
from hashlib import sha256
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from meta_source import SourceSet
from panel_graph import execute,require

NAMES=('parent','child_a','child_b','merged')
DATA={"parent.weights.json":"66c973c77d1eb89a9d1b13a27cb0fb7b3cd64ae3b66a6201b0627916392fd122","child_a.weights.json":"e7dee859fa0b81628f55103ac1c1b5e9699e329facfe3e0acbd0820a3628fd03","child_b.weights.json":"4844733d7355ef292115dc009d3c4288646e6c2a3d383934bf5c01757a02429d","merged.weights.json":"cbdde7b3f637aa5d1d5e05018cfe3aabde66eec5431570526b386ed953b53688","SCENARIOS.json":"433c6dadb3233939265391e97bddd7d9b8cfff69bad503ccbeb16cd42183b46b"}
MODULES={'numeric.py':'e3994c2d358685c922520b721c6e8ce4944f5a3501270920898fc8128d87bf52','symbolic_reference.py':'cc61bb5cbb6ac722d5584319df7e1ceaea5eabc7c7e0fa3d9c31e6391e8d5ac1'}

def checked(where,pin):
    data=where.read_bytes()
    require(sha256(data).hexdigest()==pin,where.name)
    return data

def unroll(y,n):
    require(type(y) is int and 0<=y<1<<n,'unpack')
    return tuple((y>>i)&1 for i in range(n))

def run(src,artifacts):
    tick=time.perf_counter_ns()
    for mod,d in MODULES.items():checked(src/mod,d)
    sys.path.insert(0,str(src))
    import numeric as numeric
    import symbolic_reference as ref
    require(Path(numeric.__file__).resolve()==src/'numeric.py' and
            Path(ref.__file__).resolve()==src/'symbolic_reference.py','source')
    raw={n:checked(artifacts/n,v) for n,v in DATA.items()}
    episodes=json.loads(raw['SCENARIOS.json'])
    require(len(episodes)==84,'episodes')
    source=SourceSet(HERE.parents[2])
    vm=source.bind()
    report={}
    for name in NAMES:
        weights=numeric.Weights.from_bytes(raw[name+'.weights.json'])
        require(weights.parameter_count==560 and weights.initial_state==(0,)*8,'shape')
        invoke,logs=execute(vm,weights)
        binding=sha256()
        def step(s,e):
            y=invoke(s+(e,))
            state,out,guard,active=(unroll(v,n) for v,n in zip(y,(8,8,14,14),strict=True))
            refstep=ref.step_reference(s,e,variant=name)
            rule=tuple(int(i==refstep.rule_index) for i in range(14))
            require((state,out,active)==(refstep.state,refstep.output,rule),'state/actuator/rule')
            # Every guard has its own event in these four frozen programs.
            require(guard==active,'event separation')
            binding.update(bytes((*s,e,*state,*out,*guard,*active)))
            return state,out
        state_errors=out_errors=0
        for s in product(range(2),repeat=8):
            for e in range(15):
                nxt,out=step(s,e)
                oracle=ref.step_reference(s,e)
                state_errors+=int(nxt!=oracle.state)
                out_errors+=int(out!=oracle.output)
        require(logs['calls']==3840,'domain')
        for j in range(9):
            for item in (-1,2 if j<8 else 15):
                test=[0]*9
                test[j]=item
                invoke(test,True)
        require(logs['bounds']==18,'denials')
        partitions={}
        for scenario in episodes:
            s=weights.initial_state
            target=(0,)*8
            bad=wrong=0
            for e in scenario['events']:
                s,y=step(s,e)
                gold=ref.step_reference(target,e)
                target=gold.state
                bad+=int((s,y)!=(target,gold.output))
                wrong+=int(y!=gold.output)
            rec=partitions.setdefault(scenario['partition'],dict(episodes=0,steps=0,exact=0,
                                                    actions_exact=0,bad_steps=0,wrong_actions=0))
            rec['episodes']+=1
            rec['steps']+=len(scenario['events'])
            rec['exact']+=int(not bad)
            rec['actions_exact']+=int(not wrong)
            rec['bad_steps']+=bad
            rec['wrong_actions']+=wrong
        require(logs['calls']==3840+sum(row['steps'] for row in partitions.values()),'account')
        if name=='merged':
            require(state_errors==out_errors==0 and not any(v['bad_steps'] for v in partitions.values()),
                    'merged')
        report[name]=dict(weights=weights.identity,log=logs,partitions=partitions,
                         state_errors=state_errors,out_errors=out_errors,trace=binding.hexdigest())
    source.check()
    return dict(v9=report,elapsed_ns=time.perf_counter_ns()-tick,native=False,
                devices=0,optimizer_calls=0)

if __name__=='__main__':
    print(json.dumps(run(*[Path(p).resolve() for p in sys.argv[1:]]),sort_keys=True,separators=(',',':')))
