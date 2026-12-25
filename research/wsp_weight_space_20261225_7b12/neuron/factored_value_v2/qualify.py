"""Actual new evaluator qualification on a synthetic 33-coordinate DAG."""
import ast
import json
import struct
import sys
import time
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'alpha_value_v2'))
sys.path.insert(0,str(HERE.parent))
import io_tools as io
from circuit import Circuit


class Synthetic:
    def __init__(self):
        self.cost=F(1,100)
        self.counts=defaultdict(int)
        self.world=dict(states=[dict(tick=t,synthetic=True) for t in (4,5,5,6,6)],
            masks=[[1,1,1,0,1,1],[1,1,0,0,1,1],[1,1,0,0,1,1],[1,0,0,0,1,1],[1,0,0,0,1,1]])
        identity=tuple(tuple(F(i==j) for j in range(33)) for i in range(33))
        self.transition=[identity]*6
    def checked(self,x):
        assert max(abs(x.numerator).bit_length(),x.denominator.bit_length())<=65536
        return x
    def utility(self,r):return r-5*max(-r-F(1,3),F(0))
    def terminals(self,index,fee):
        return {0:[(self.utility(-fee)-self.cost,)*33],
            4:[tuple(self.utility((1 if i!=0 else -1)-fee)-self.cost for i in range(33))],
            5:[tuple(self.utility((1 if i==0 else -1)-fee)-self.cost for i in range(33))]}
    def branches(self,index,action):
        if index==0 and action==2:
            left=tuple(F(i==0) for i in range(33))
            return [(1,F(1,20),left),(2,F(1,20),tuple(1-x for x in left))]
        return [(1 if index==0 else index+2,F(1,100),(F(1),)*33)]
    def dot(self,q,v):
        self.counts['dot_calls']+=1
        return sum((x*y for x,y in zip(q,v)),F(0))
    def advance(self,q,tick):
        self.counts['identity_propagations']+=1
        return tuple(q)


def reference(machine,index,fee,depth,belief):
    assert sum(belief,F(0))==1
    values={a:sum((x*y for x,y in zip(belief,rows[0])),F(0))
        for a,rows in machine.terminals(index,fee).items()}
    if depth:
        for action in (1,2,3):
            if not machine.world['masks'][index][action]:continue
            value=-machine.cost
            for child,cost,emission in machine.branches(index,action):
                raw=tuple(x*y for x,y in zip(belief,emission))
                probability=sum(raw,F(0))
                if probability:
                    child_values=reference(machine,child,fee+cost,depth-1,tuple(x/probability for x in raw))
                    value+=probability*max(child_values.values())
            values[action]=value
    return values


def main():
    start=time.process_time()
    protocol=json.loads((HERE/'SYNTHETIC_PROTOCOL.json').read_text())
    for name,pin in protocol['source_pins'].items():assert io.pin((HERE/name).read_bytes())==pin
    machine=Synthetic();counts=defaultdict(int)
    circuit=Circuit(machine,[dict(state=0,fee='0')],counts)
    equalities=homogeneous=0
    for k in range(8):
        belief=(F(k,7),)+(F(0),)*31+(F(7-k,7),)
        for depth in (0,1,2):
            actual=circuit.values(0,F(0),depth,belief)
            expected=reference(machine,0,F(0),depth,belief)
            assert actual==expected
            equalities+=len(actual)
        half=circuit.values(0,F(0),2,tuple(x/2 for x in belief))
        assert half=={a:v/2 for a,v in actual.items()}
        homogeneous+=1
    assert all(x==0 for x in circuit.values(0,F(0),2,(F(0),)*33).values())
    middle=(F(1,2),)+(F(0),)*31+(F(1,2),)
    assert max(circuit.values(0,F(0),2,middle).values())>max(circuit.values(0,F(0),0,middle).values())
    assert circuit.values(0,F(0),2,(F(1),)+(F(0),)*32)!=circuit.values(0,F(0),2,(F(0),)*32+(F(1),))
    stored={}
    def writer(name,raw,binary=False):
        assert binary and name not in stored
        stored[name]=raw
        return io.pin(raw)
    program=circuit.export(writer)
    source=ast.parse((HERE/'driver.py').read_bytes())
    definitions=[n for n in source.body if isinstance(n,ast.FunctionDef) and n.name=='verify_program']
    assert len(definitions)==1
    namespace=dict(io=io,struct=struct,F=F)
    exec(compile(ast.Module(body=definitions,type_ignores=[]),'actual-new-verifier','exec'),namespace)
    verification=namespace['verify_program'](program,stored['PARAMETERS.q48le'])
    rejected=0
    for damaged in (stored['PARAMETERS.q48le'][:-1],stored['PARAMETERS.q48le']+b'\0'):
        try:namespace['verify_program'](program,damaged)
        except AssertionError:rejected+=1
        else:raise AssertionError('damaged parameter artifact accepted')
    result=dict(schema='hepta-factored-implementation-qualification-v1',completed=True,
        all_legal_action_equalities=equalities,positive_homogeneity_checks=homogeneous,
        zero_mass_passed=True,node_only_cache_counterexample_passed=True,
        depthless_cache_counterexample_passed=True,export_verification=verification,
        damaged_artifact_rejections=rejected,counts=dict(counts),machine_counts=dict(machine.counts),
        new_real_model_or_world_reads=0,new_real_value_DPs=0,new_Actor_calls=0,
        new_gradients=0,CPU_seconds=time.process_time()-start)
    with (HERE/'SYNTHETIC_QUALIFICATION.json').open('xb') as stream:stream.write(io.encoded(result))
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':main()
