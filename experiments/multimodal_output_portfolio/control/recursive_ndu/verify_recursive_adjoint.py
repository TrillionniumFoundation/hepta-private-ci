#!/usr/bin/env python3
"""Finite-policy adjoint witnesses independent of generator training."""
import argparse, hashlib, itertools, json, math, platform, time, unittest
from decimal import Decimal, localcontext
from pathlib import Path
from recursive_adjoint import fixed_policy_adjoint
from risk_reference import ce
G=(((1,2),),((3,4),),((5,6),),((-1,-1),),((-1,-1),),((-1,-1),),((-1,-1),))
DEPTH=(0,1,1,2,2,2,2); POLICY=(0,0,-1,-1,-1,-1,-1)
U=((.3,.7),(.1,.6),(.1,.9),(.2,.4),(.7,.8),(.5,.2),(.6,.1))
P=(.3,.7); W={}

def solve(u=U,eta=(4,4,4),policy=POLICY,price=.03,budget=5,p=P,coins=(.5,.5)):
    return fixed_policy_adjoint(u,p,policy,G,DEPTH,eta,(2,),budget=budget,
        initial_mac=1,price=price,coin_probabilities=coins)

def flat_decimal(u,policy,eta,price=.03):
    entries=[]
    with localcontext() as ctx:
        ctx.prec=90; e=Decimal.from_float(float(eta))
        for bits in itertools.product((0,1),repeat=2):
            i=0; spent=1
            for bit in bits:
                if policy[i]==-1: break
                spent+=2; i=G[i][policy[i]][bit]
            for h,p in enumerate(P):
                net=Decimal.from_float(float(u[i][h]))-Decimal.from_float(price)*spent
                mass=Decimal.from_float(p)/sum(Decimal.from_float(t) for t in P)/4
                entries.append((i,h,net,mass))
        moment=sum(m*((-e*v).exp() if eta else 1) for _,_,v,m in entries)
        v=-moment.ln()/e if eta else sum(v*m for _,_,v,m in entries)
        weights=[[Decimal(0)]*2 for _ in range(7)]
        for i,h,x,m in entries: weights[i][h]+=m*((-e*x).exp() if eta else 1)/moment
        return float(v),[[float(x) for x in row] for row in weights]

class Witnesses(unittest.TestCase):
    def close(self,a,b,tol=2e-12): self.assertLessEqual(abs(float(a)-float(b)),tol)

    def test_mass_flatten_and_coordinates(self):
        max_flat=max_fd=0.; configurations=0
        for eta in ((0,0,0),(1,1,1),(4,4,4),(2,4,8)):
            r=solve(eta=eta); weights=r["utility_weights"]
            self.close(r["weights_sum"],1)
            self.assertTrue(all(w>=0 for row in weights for w in row))
            self.assertEqual(r["terminal_nodes"],(2,3,4))
            self.close(r["expected_generation_mac"],4)
            self.assertEqual(r["maximum_generation_mac"],5)
            if len(set(eta))==1:
                v,w=flat_decimal(U,POLICY,eta[0])
                self.close(r["root_value"],v)
                error=max(abs(weights[i][h]-w[i][h]) for i in range(7) for h in range(2))
                self.assertLessEqual(error,2e-12); max_flat=max(max_flat,error)
            for i,h in itertools.product(range(7),range(2)):
                plus=[list(row) for row in U]; minus=[list(row) for row in U]
                plus[i][h]+=1e-6; minus[i][h]-=1e-6
                fd=(solve(plus,eta)["root_value"]-solve(minus,eta)["root_value"])/2e-6
                max_fd=max(max_fd,abs(fd-weights[i][h])); self.close(fd,weights[i][h],2e-9)
            configurations+=1
        W["coordinate_and_flatten"]={"profiles":configurations,"coordinate_derivatives":56,
             "maximum_constant_eta_weight_error":max_flat,"maximum_finite_difference_error":max_fd}

    def test_variable_eta_not_flat(self):
        r=solve(eta=(2,4,8)); differences={}
        for eta in (2,8):
            _,w=flat_decimal(U,POLICY,eta)
            error=max(abs(r["utility_weights"][i][h]-w[i][h]) for i in range(7) for h in range(2))
            self.assertGreater(error,.001); differences[str(eta)]=error
        W["variable_eta_flat_weight_mismatch"]=differences

    def test_zero_probability_and_budget(self):
        policy=(0,-2,-1,-2,-2,-2,-2)
        r=solve(policy=policy,coins=(0,1),p=(0,1),budget=3)
        self.assertEqual(r["terminal_nodes"],(2,))
        self.close(r["utility_weights"][2][1],1)
        self.close(r["expected_generation_mac"],3)
        with self.assertRaises(ValueError): solve(budget=4)
        bad=list(G);bad[0]=((0,2),)
        with self.assertRaises(ValueError):
            fixed_policy_adjoint(U,P,POLICY,bad,DEPTH,(4,4,4),(2,),
                                  budget=5,initial_mac=1,price=.03)
        W["zero_probability_and_feasibility"]={"terminal":2,"unit_weight":r["utility_weights"][2][1],
                                               "budget_rejected":4,"cycle_rejected":True}

    def test_price_derivative_is_risk_weighted(self):
        r=solve(); derivative=-1-sum(2*r["node_adjoint"][i] for i in r["visited_nodes"] if POLICY[i]>=0)
        fd=(solve(price=.030001)["root_value"]-solve(price=.029999)["root_value"])/2e-6
        self.close(derivative,fd,2e-9)
        self.assertGreater(abs(-derivative-r["expected_generation_mac"]),.001)
        W["price_derivative"]={"adjoint":derivative,"finite_difference":fd,
                              "physical_expected_mac":r["expected_generation_mac"]}

    def generated_quality(self,theta):
        z=[math.tanh(.7*theta)]; dz=[.7*(1-z[0]**2)]
        for i in range(1,7):
            parent=(i-1)//2; sign=-1 if i%2 else 1
            z.append(math.tanh(theta*z[parent]+.12*sign))
            dz.append((1-z[-1]**2)*(z[parent]+theta*dz[parent]))
        u=[]; du=[]; decode_only=[]
        for latent,dlatent in zip(z,dz):
            y=math.tanh(1.2*latent+.2*theta)
            dy=(1-y*y)*(1.2*dlatent+.2)
            values=[math.exp(-(y-target)**2) for target in (-.4,.6)]
            u.append(values)
            du.append([-2*(y-target)*value*dy for target,value in zip((-.4,.6),values)])
            decode_only.append([-2*(y-target)*value*(1-y*y)*.2
                                for target,value in zip((-.4,.6),values)])
        return u,du,decode_only

    def test_true_quality_to_shared_parameter(self):
        rows=[]
        for eta in ((4,4,4),(2,4,8)):
            u,du,local=self.generated_quality(.4); r=solve(u,eta)
            gradient=math.fsum(w*d for wr,dr in zip(r["utility_weights"],du) for w,d in zip(wr,dr))
            wrong=math.fsum(w*d for wr,dr in zip(r["utility_weights"],local) for w,d in zip(wr,dr))
            vp=solve(self.generated_quality(.400001)[0],eta)["root_value"]
            vm=solve(self.generated_quality(.399999)[0],eta)["root_value"]
            fd=(vp-vm)/2e-6
            self.close(gradient,fd,2e-9); self.assertGreater(abs(gradient-wrong),.001)
            rows.append({"eta":eta,"quality_path_vjp":gradient,"finite_difference":fd,"decode_only_wrong":wrong})
        W["true_quality_shared_parameter"]=rows

    def test_probability_parameter_needs_score_term(self):
        rows=[]; u=(-.1,.8)
        for eta in (0,2):
            q=.5; score=(1-q,-q)
            if eta:
                raw=[q*math.exp(-eta*u[0]),(1-q)*math.exp(-eta*u[1])]
                w=[v/sum(raw) for v in raw]; g=-sum(a*b for a,b in zip(w,score))/eta
            else: g=sum(p*x*s for p,x,s in zip((q,1-q),u,score))
            qp=1/(1+math.exp(-1e-6)); qm=1/(1+math.exp(1e-6))
            fd=(ce(u,eta,(qp,1-qp))-ce(u,eta,(qm,1-qm)))/2e-6
            self.close(g,fd,2e-9); self.assertGreater(abs(g),.1)
            rows.append({"eta":eta,"score_term":g,"finite_difference":fd,"fixed_utility_only_gradient":0})
        W["changing_probability_score_term"]=rows

    def test_maximum_policy_tie_and_unique_envelope(self):
        stop=(-1,)*7; go=(0,-1,-1,-1,-1,-1,-1)
        def value(theta,policy):
            u=((theta,),)+((-theta,),)*6
            return solve(u,(4,4,4),policy,price=0,p=(1,))["root_value"]
        for theta in (-.2,.2):
            chosen=stop if theta>0 else go
            fd=(max(value(theta+1e-6,stop),value(theta+1e-6,go))-
                max(value(theta-1e-6,stop),value(theta-1e-6,go)))/2e-6
            self.close(fd,1 if chosen==stop else -1,2e-9)
        right=max(value(1e-6,stop),value(1e-6,go))/1e-6
        left_direction=max(value(-1e-6,stop),value(-1e-6,go))/1e-6
        self.close(right,1);self.close(left_direction,1)
        W["max_policy_boundary"]={"unique_gradients":[-1,1],"tie_right_direction":right,
            "tie_left_direction":left_direction,"chosen_stop_gradient_dot_left":-1,
            "interpretation":"An active policy derivative is not every directional derivative at a tie."}

def main():
    parser=argparse.ArgumentParser();parser.add_argument("--output",required=True);args=parser.parse_args()
    tick=time.perf_counter()
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Witnesses))
    root=Path(__file__).resolve().parent
    report={"schema":"fixed-policy-recursive-adjoint-witness-v1","complete":result.wasSuccessful(),
        "tests":result.testsRun,"failures":len(result.failures),"errors":len(result.errors),
        "seconds":time.perf_counter()-tick,"python":platform.python_version(),"witnesses":W,
        "source_sha256":hashlib.sha256((root/"recursive_adjoint.py").read_bytes()).hexdigest(),
        "verifier_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "risk_reference_sha256":hashlib.sha256((root/"risk_reference.py").read_bytes()).hexdigest(),
        "limits":["Fixed policy and fixed probabilities, not an actor gradient.",
                  "A terminal utility VJP still requires the true generator quality path.",
                  "No claim of global model-weight optimality.",
                  "Float witnesses, not outward-rounded formal certificates."]}
    Path(args.output).write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:report[k] for k in ("complete","tests","failures","errors","seconds","source_sha256")}))
    return 0 if result.wasSuccessful() else 1

if __name__=="__main__": raise SystemExit(main())

