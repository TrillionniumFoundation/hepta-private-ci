"""Post hoc finite proof for the pre-action gate. No UI or privileged state."""
from pathlib import Path
from itertools import product
from collections import Counter
import json
R=json.loads(Path(__file__).with_name("ROLES.json").read_bytes())
OPS="+-*"
WORLDS=R["profiles"]


def permit(role,possible,*,stable=False):
    # If the environment may arbitrarily change at action time, earlier
    # observations provide no restriction on that action's actual binding.
    if role not in OPS or len(role)!=1:
        raise ValueError("role")
    worlds=possible if stable else WORLDS
    keys={OPS[p.index(role)] for p in worlds}
    return keys.pop() if len(keys)==1 else None


def beliefs(observation,code,radius):
    if len(observation)!=len(code[0]):
        raise ValueError("word width")
    return [w for w,r in zip(WORLDS,code) if sum(x!=y for x,y in zip(observation,r))<=radius]


def analyze():
    # All nonempty subsets of 6 worlds, all 3 roles. A non-unique inverse
    # key has no possible deterministic universally-correct selection.
    accepted=blocked=0
    for flags in product((0,1),repeat=6):
        subset=[p for p,used in zip(WORLDS,flags) if used]
        if not subset:
            continue
        for role in OPS:
            action=permit(role,subset,stable=True)
            valid=[k for k in OPS if all(p[OPS.index(k)]==role for p in subset)]
            if valid!=([action] if action else []) or permit(role,subset) is not None:
                raise ValueError("gate inconsistency")
            accepted+=int(action is not None)
            blocked+=int(action is None)
    profiles={}
    for name,radius in (("short",0),("short",1),("long",1)):
        code=R[name]["code"]
        counts=Counter()
        for world,c in zip(WORLDS,code):
            clean=beliefs(c,code,radius)
            for role in OPS:
                k=permit(role,clean,stable=True)
                counts["clean_accepted" if k else "clean_declined"]+=1
                if k and world[OPS.index(k)]!=role:
                    raise ValueError("clean mismatch")
            for j in range(len(c)):
                for perturbed in set(row[j] for row in code)-{c[j]}:
                    s=beliefs(c[:j]+[perturbed]+c[j+1:],code,radius)
                    for role in OPS:
                        key=permit(role,s,stable=True)
                        counts["fault_declined" if not key else
                               ("fault_correct" if world[OPS.index(key)]==role else "fault_wrong")]+=1
        profiles[name+"_"+str(radius)]=dict(counts)
    return dict(all_role_subsets=accepted+blocked,bounded_stable_permitted=accepted,
                bounded_stable_declined=blocked,arbitrary_change_permitted=0,tests=profiles)


if __name__=="__main__":
    print(json.dumps(analyze(),indent=2,sort_keys=True))
