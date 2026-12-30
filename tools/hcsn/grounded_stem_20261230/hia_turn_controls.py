"""Identity checks and exhaustive scalar boundary probes on the real unmodified interpreter."""
import sys,json
from pathlib import Path
from hashlib import sha256
from time import monotonic_ns
import hepta.hia_program as vmcore
import turn_policy as p
if __package__:
    from . import hia_turn as h, hia_turn_cases as c
else:
    import hia_turn as h, hia_turn_cases as c
need=c.need
HERE=Path(__file__).resolve().parent
PINS={"turn_policy.py":"98f00be3c451ae01e195b404d49d50ac2a4e7a78300ce9b8f9c547ceae22f8e8",
      "hia_action.py":"89a39bb827b5b4c483d64ff25f4a1ef2849dc587cd33b543fb8e4a44dacffc0d",
      "turn_roles.py":"5363ad4fd1cd8918e52b04f36c54fa8ae1c593bc2204165e4c2f76be69c0ba8b",
      "turn_clock.py":"92a5b6027c2e5320553f40061488e823bcadb22577df0ed6920f9f3746cb73e2",
      "turn_events.py":"3e817a21987669815e18fe2245474ab7fd55f8dd08ae75165249dc6129680492",
      "turn_role_physical.json":"3dd98824b3404d94dc1ead6cf80a7f43f0a7ab6588c05c6e59d55c909eecfb30",
      "hia-vm-sources.sha256":"36bd0fbede185258591a3f4e38038729dd88c084b7f0074f9b0cdfcba8a7ba48"}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def verify(vm):
    root=Path(p.__file__).resolve().parent
    need({name:digest(root/name) for name in PINS}==PINS,"frozen files")
    for name in ("hia_action","turn_policy","turn_roles","turn_events","turn_clock"):
        need(Path(sys.modules[name].__file__).resolve()==root/(name+".py"),"turn module origin")
    need(Path(vmcore.__file__).resolve()==vm.resolve()/"hepta/hia_program.py","VM origin")
    lines=(root/"hia-vm-sources.sha256").read_text().splitlines()
    need(len(lines)==26,"VM source count")
    for line in lines:
        expected,k=line.split()
        need(digest(vm/k)==expected,"VM source pin")
    need(len(p.WEIGHTS)==33 and p.Q==h.Q and c.MODES==h.MODES,"profile")
    return PINS


def build(probes):
    graph=h.graph(p.ev.KEYS,p.WEIGHTS,probes)
    program=vmcore.verify_program(graph)
    about=dict(size=len(program.canonical_bytes),identity=sha256(program.canonical_bytes).hexdigest(),
               kernels=c.fp(graph["functions"][:7]),shapes={fn["name"]:[len(fn["params"]),len(fn["returns"])]
                 for fn in graph["functions"]})
    return program,about


def execute(core,fn,data):
    r=vmcore.execute_program(core,fn,data)
    need(r["status"]=="returned" and r["word_bits"]==64 and r["claims"]["finite_core_execution"] and
         r["resources"]["peak_bytes"]==0 and r["program_sha256"]==sha256(core.canonical_bytes).hexdigest(),"receipt")
    return r["values"],r["steps"]


def trapped(core,bad):
    names=[]
    for label,fn,x in bad:
        try:
            execute(core,fn,x)
        except Exception as exc:
            need(type(exc).__name__=="HIAProgramTrap" and "BOUNDS" in str(exc),"unexpected error")
            names.append(label)
        else:
            raise ValueError("invalid input accepted")
    return names


def main(vm):
    pins=verify(vm)
    core,about=build(True)
    probes=list(c.boundaries())
    need(len(probes)%h.BLOCK==0,"alignment")
    outputs=[]
    steps=[]
    start=monotonic_ns()
    for i in range(0,len(probes),h.BLOCK):
        row,n=execute(core,"boundary",sum(probes[i:i+h.BLOCK],[]))
        need(len(row)==h.BLOCK*11,"boundary width")
        outputs.extend(row[j:j+11] for j in range(0,len(row),11))
        steps.append(n)
    elapsed=monotonic_ns()-start
    for x,y in zip(probes,outputs,strict=True):
        state=x[:3]
        want=list(p.step(state,0)+p.step(state,p.Q))
        want+=[int(p.recall(state,m,bool(x[3]))) for m in h.MODES]
        want.append(int(p.permits(tuple(x[4:]))))
        need(y==want==c.expected(x),"scalar mismatch")
    need(p.permits.cache_info().currsize==256,"bit coverage")
    cases=[]
    for n in (-1,8193):
        for i in range(3):
            case=[0,0,0,1]
            case[i]=n
            cases.append((f"x{i}={n}","step",case))
    for n in (-1,2):
        cases.extend([(f"pulse={n}","step",[0,0,0,n]),(f"live={n}","recall",[0,0,0,2,n])])
        for i in range(8):
            row=[1]*8
            row[i]=n
            cases.append((f"gate{i}={n}","permits",row))
    for n in (-1,4):
        cases.append((f"mode={n}","recall",[1,1,1,n,0]))
    return dict(schema="hia.turn.controls.v1",pins=pins,program=about,inputs=c.fp(probes),outputs=c.fp(outputs),
                code={k:digest(HERE/k) for k in ("hia_turn.py","hia_turn_cases.py","hia_turn_controls.py")},
                rows=len(probes),calls=len(steps),ticks=sum(steps),peak=max(steps),elapsed_ns=elapsed,
                traps=trapped(core,cases),witnesses=c.shortest())


if __name__=="__main__":
    print(json.dumps(main(Path(sys.argv[1])),sort_keys=True,indent=2))
