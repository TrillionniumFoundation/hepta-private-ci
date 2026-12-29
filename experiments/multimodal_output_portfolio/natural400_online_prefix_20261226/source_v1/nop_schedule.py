"""Qualification-only explicit draws from the separately paid N=1 reference."""
import natural400_core as core
from nop_sampling import midpoint

def paths():
    result=[()]
    for action in (1,2):
        for sign in (-1,1):
            prefix=((action,sign),);result.append(prefix)
            for second in (1,2):
                for signal in (-1,1):result.append(prefix+((second,signal),))
    if len(result)!=21 or len(set(result))!=21:raise AssertionError("Fixed twenty-one histories")
    return tuple(result)

def build(reference):
    if type(reference) is not core.Tree or reference.static or len(reference.packets)!=1:
        raise ValueError("Fresh complete dynamic N=1 reference required")
    reference.validate()
    if set(reference.nodes)!=set(paths()):raise ValueError("Complete fixed history membership")
    result=[]
    for ordinal,path in enumerate(paths()):
        current=();draws=[];evidence=[]
        for action,sign in path:
            node=reference.nodes[current]
            action_row=midpoint(tuple(float(x) for x in node.policy[0]),action)
            p=float(node.signals[action].probability_plus[0])
            signal_row=midpoint((1.-p,p),0 if sign==-1 else 1)
            draws.extend((action_row["uniform"],signal_row["uniform"]))
            evidence.extend(({"history":current,"kind":"action","record":action_row},
                             {"history":current,"kind":"innovation","record":signal_row}))
            current=current+((action,sign),)
        if len(path)<2:
            stop=midpoint(tuple(float(x) for x in reference.nodes[path].policy[0]),0)
            draws.append(stop["uniform"])
            evidence.append({"history":path,"kind":"stop","record":stop})
        if not 1<=len(draws)<=4:raise AssertionError("Bounded explicit coverage stream")
        result.append({"case":"dynamic_%02d"%ordinal,"expected_path":path,
                       "uniforms":tuple(draws),"derivation":tuple(evidence)})
    return tuple(result)
