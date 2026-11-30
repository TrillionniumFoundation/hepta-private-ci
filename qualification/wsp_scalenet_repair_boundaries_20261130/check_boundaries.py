"""Pure source/algebra qualification; never executes a model definition."""
import ast
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import time
import unittest

ROOT=Path(__file__).resolve().parent
SOURCE_SHA="ea507144a8a10db71fe2692d9845c966a297f8ff6cff0801dc450a226f0faec6"
OBSERVED={}

def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def source(raw):
    if pin(raw)!={"bytes":5293,"sha256":SOURCE_SHA}:
        raise ValueError("exact reviewed public source required")
    return ast.parse(raw,filename="SOURCE_EXCERPT.py")

def method(tree,cls,name):
    c=next(x for x in tree.body if isinstance(x,ast.ClassDef) and x.name==cls)
    return next(x for x in c.body if isinstance(x,ast.FunctionDef) and x.name==name)

def assignment_index(nodes,name):
    matches=[]
    for i,node in enumerate(nodes):
        targets=getattr(node,"targets",[])
        if any(isinstance(t,ast.Name) and t.id==name for t in targets):
            matches.append(i)
    if len(matches)!=1:
        raise ValueError("one direct assignment")
    return matches[0]

def occurs_under(root,predicate,guard):
    found=[]
    def walk(node,ancestors):
        if predicate(node):
            found.append(any(guard(a) for a in ancestors))
        for child in ast.iter_child_nodes(node):
            walk(child,ancestors+[node])
    walk(root,[])
    return found

class Boundaries(unittest.TestCase):
    def test_source_causal_order_and_noop(self):
        tree=source((ROOT/"SOURCE_EXCERPT.py").read_bytes())
        series=method(tree,"Mix","series")
        loop=next(x for x in series.body if isinstance(x,ast.For))
        branch=next(x for x in loop.body if isinstance(x,ast.If))
        self.assertEqual(ast.unparse(branch.test),"self.kind == 'lif'")
        full=branch.orelse
        names=("factor","E","L","rec","mark","mean","drift","release")
        positions=[assignment_index(full,n) for n in names]
        self.assertEqual(positions,sorted(positions))
        self.assertEqual(ast.unparse(full[positions[-1]].value),"0.27 * refractory")
        self.assertEqual(ast.unparse(full[positions[4]].value),"0.085 * signal.tanh()")
        forward=method(tree,"Mix","forward")
        self.assertEqual(ast.unparse(forward.body[-1]),"return torch.cat(outs, dim=1)")
        self.assertTrue(any(isinstance(x,ast.Call) and ast.unparse(x)=="outs.append(row[0])"
                            for x in ast.walk(forward)))
        feat=method(tree,"ScaleNet","feat")
        uses=occurs_under(feat,lambda x:isinstance(x,ast.Attribute)
                          and ast.unparse(x)=="self.pos",
                          lambda x:isinstance(x,ast.If)
                          and ast.unparse(x.test)=="self.kind == 'attention'")
        self.assertEqual(uses,[True])
        self.assertEqual(ast.unparse(feat.body[-1]),"return w @ self.proj")
        init=method(tree,"ScaleNet","__init__")
        self.assertIn("m.equity.zero_()",ast.unparse(init))
        self.assertIn("m.loss.zero_()",ast.unparse(init))
        self.assertIn("live = self.reset.expand",ast.unparse(forward))
        for altered in [(ROOT/"SOURCE_EXCERPT.py").read_bytes().replace(b".27*refractory",b".28*refractory"),
                        (ROOT/"SOURCE_EXCERPT.py").read_bytes()+b"\n"]:
            with self.assertRaises(ValueError):source(altered)
        OBSERVED["source"]={"hash_bound_source_parsed":True,"model_definition_executed":False,
                           "changed_source_refusals":2,"pos_reads_in_feat":1}

    def test_fixed_input_scaling_and_price_collision(self):
        dot=lambda a,b:sum((x*y for x,y in zip(a,b,strict=True)),F(0))
        x=[F(2),F(-1)];v=[F(1,3),F(5,7)]
        wi=[F(2,3),F(-3,2)];wf=[F(4,5),F(2,7)]
        bi,bf=F(7,11),F(-2,13)
        old=dot(wi,x)+bi+dot(wf,v)+bf
        for k in (F(1,2),F(2)):
            edited=dot([k*a for a in wi],x)+k*bi+dot([k*a for a in wf],v)+k*bf
            self.assertEqual(edited,k*old)
        price=lambda e,p:F(3,20)*e/(1+e)-F(1,4)*p/(1+p)
        self.assertEqual(price(F(0),F(0)),price(F(1),F(3,7)))
        self.assertEqual(price(F(1),F(3,7)),0)
        drift=lambda e,p,mu:F(2,25)*e/(1+e)*(F(9,20)-mu)-F(3,25)*p/(F(1,10)+p)
        d=drift(F(1),F(3,7),F(9,20))
        self.assertEqual(d,F(-18,185))
        self.assertNotEqual(d,drift(F(0),F(0),F(9,20)))
        # Rational reduction of the exact derivative-ratio inequality:
        # y=cosh(s/2)^2; ratio>1 iff 4y^2-6y+1>0.
        for y in (F(1),F(2),F(3,2)):
            ratio=F(1,2)*(2*y-1)**2/y
            self.assertEqual(ratio-1,(4*y*y-6*y+1)/(2*y))
        self.assertEqual((346*346+346)*2,240124)
        self.assertEqual(1047612-240124,807488)
        OBSERVED["signal_price"]={"exact_binary_power_affine_cases":2,
                                 "abstract_price_collision":True,
                                 "different_drift":"-18/185",
                                 "actual_reachability_claim":False}

    def test_reset_dependency_and_wall_path(self):
        def earliest(price):
            ell=fire=mark=False
            times=[]
            for tick in range(5):
                ep=ell and price
                next_mark=mark or fire or ep
                next_fire=ell or next_mark or ep
                # Release-only reset change can first inject at tick1,
                # because original r0=0 while original r1 may be positive.
                next_ell=ell or next_mark or ep or tick>=1
                times.append(next_mark)
                ell,fire,mark=next_ell,next_fire,next_mark
            return times
        self.assertEqual(earliest(True),[False,False,True,True,True])
        self.assertEqual(earliest(False),[False,False,False,True,True])
        for neighbor in (3,5):
            reset=[F(0)]*12
            reset[4]=F(7,8);reset[neighbor]=F(1,8)
            self.assertEqual(sum(reset),1)
            self.assertTrue(all(v>=0 for v in reset))
        rho=F(27,100);r=F(3,7);fire=F(0)
        self.assertEqual(r+fire-rho*r,F(73,100)*r)
        x,delta,T,sigma=F(1,20),F(1,10),F(1,4),F(1,4)
        mu=-delta/T
        self.assertEqual(mu,F(-2,5));self.assertLess(x-delta,0)
        span=sigma*F(1,2)
        a=(-x-mu*T)/span;b=(-x+mu*T)/span;c=-2*mu*x/(sigma*sigma)
        self.assertEqual((a,b,c),(F(2,5),F(-6,5),F(16,25)))
        phi=lambda z:.5*math.erfc(-z/math.sqrt(2))
        h=phi(float(a))+math.exp(float(c))*phi(float(b))
        self.assertTrue(.87<h<.88)
        OBSERVED["reset_wall"]={"earliest_possible_full":2,"earliest_possible_noprice":3,
          "linear_wall_scalar_float_display":h,"instantaneous_jump_hit_exact":"1",
          "actual_source_semantics_fault_proven":False,"actual_model_calls":0}

    def test_affine_bias_and_anchored_ridge(self):
        # Full row rank W=[[2,0,0],[0,3,0]]: closest center preserves nullspace.
        c0=[F(5),F(7),F(11)];bias=[F(1),F(-2)]
        center=[-bias[0]/2,-bias[1]/3,c0[2]]
        self.assertEqual([2*center[0],3*center[1]],[-bias[0],-bias[1]])
        self.assertEqual(center[2],c0[2])
        # Rank deficient W=[[1,0],[0,0]] can never realize second bias1.
        zero_row=[F(0),F(0)]
        desired_second_bias=F(1)
        self.assertTrue(all(a==0 for a in zero_row))
        self.assertNotEqual(-desired_second_bias,0)
        x=[F(1),F(2)];target=[F(1),F(-1)];lam=F(1)
        g=sum(z*z for z in x)/2+lam
        rhs=sum(a*b for a,b in zip(x,target,strict=True))/2
        d=rhs/g
        loss=lambda q:sum((a*q-b)**2 for a,b in zip(x,target,strict=True))/2+lam*q*q
        self.assertEqual(d,F(-1,7));self.assertEqual(loss(d),F(13,14))
        for q in (F(0),F(1),F(-2,3)):
            self.assertEqual(loss(q)-loss(d),g*(q-d)**2)
            self.assertLessEqual(loss(d),loss(q))
        self.assertEqual(F(0)/g,0)
        # Joint W/-W gauges agree, but their weight midpoint loses separation.
        identity=[[F(1),F(0)],[F(0),F(1)]]
        negative=[[-x for x in row] for row in identity]
        gram=lambda a:[[sum(x*y for x,y in zip(r,s,strict=True)) for s in a] for r in a]
        self.assertEqual(gram(identity),gram(negative))
        middle=[[(x+y)/2 for x,y in zip(r,s,strict=True)] for r,s in zip(identity,negative,strict=True)]
        self.assertTrue(all(x==0 for row in middle for x in row))
        self.assertLess(math.log1p(math.exp(-1/.15)),math.log(2))
        OBSERVED["affine_ridge"]={"full_row_rank_bias_case":True,
          "rank_deficient_bias_obstruction":True,"exact_quadratic_optimum":"13/14",
          "consensus_residual_solution":"0","unaligned_gauge_midpoint_collapse":True,
          "InfoNCE_guarantee":False}

def main():
    cpu,wall=time.process_time(),time.monotonic()
    p_raw=(ROOT/"PROTOCOL.json").read_bytes();p=json.loads(p_raw)
    for name,expected in p["files"].items():
        raw=(ROOT/name).read_bytes()
        if pin(raw)!=expected:raise ValueError("qualification source identity: "+name)
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(Boundaries)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    answer={"schema":"scalenet-source-algebra-repair-boundaries-v1",
      "status":"PASS" if result.wasSuccessful() else "FAIL",
      "groups_run":result.testsRun,"failures":len(result.failures),"errors":len(result.errors),
      "protocol_sha256":hashlib.sha256(p_raw).hexdigest(),"observed":OBSERVED,
      "python":platform.python_version(),"numpy_imported":"numpy" in sys.modules,
      "torch_imported":"torch" in sys.modules,"actual_checkpoints_read":0,
      "actual_model_forwards":0,"actual_candidate_edits":0,"optimizer_steps":0,
      "new_worlds":0,"DEV_or_held_used":False,
      "body_cpu_seconds":time.process_time()-cpu,"body_wall_seconds":time.monotonic()-wall}
    raw=(json.dumps(answer,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    with (ROOT/"CONTROL_RESULT.json").open("xb") as f:f.write(raw)
    print(json.dumps({"result":pin(raw),"status":answer["status"],"groups":result.testsRun}))
    return 0 if result.wasSuccessful() else 1

if __name__=="__main__":
    raise SystemExit(main())
