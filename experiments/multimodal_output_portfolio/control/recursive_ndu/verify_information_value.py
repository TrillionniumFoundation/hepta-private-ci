#!/usr/bin/env python3
"""Independent terminal-policy/Decimal witnesses for information value."""
import argparse, hashlib, itertools, json, math, random, time, unittest
from decimal import Decimal, localcontext
from pathlib import Path
from information_value import (baseline_moment_bound, information_tree_value,
    known_signal_value, rejection_with_external_errors, signal_statistics)
TOL=2e-12
W={}

def dp(p):
    q=[Decimal.from_float(float(x)) for x in p]
    return [x/sum(q) for x in q]

def dc(u,p,eta):
    d=[Decimal.from_float(float(x)) for x in u]; p=dp(p); e=Decimal.from_float(float(eta))
    return sum(a*b for a,b in zip(p,d)) if not e else -sum(a*(-e*b).exp() for a,b in zip(p,d)).ln()/e

def enum(u,p,k,eta):
    p=dp(p); k=[dp(row) for row in k]; e=Decimal.from_float(float(eta)); best=None; count=0
    for policy in itertools.product(range(len(u)),repeat=len(k[0])):
        if not e:
            v=sum(p[h]*k[h][z]*Decimal.from_float(float(u[policy[z]][h])) for h in range(len(p)) for z in range(len(k[0])))
        else:
            m=sum(p[h]*k[h][z]*(-e*Decimal.from_float(float(u[policy[z]][h]))).exp() for h in range(len(p)) for z in range(len(k[0])))
            v=-m.ln()/e
        best=v if best is None else max(best,v); count+=1
    return best,count

class Witnesses(unittest.TestCase):
    def close(self,a,b,tol=TOL):
        self.assertLessEqual(abs(float(a)-float(b)),tol)

    def test_independent_or_irrelevant(self):
        r=known_signal_value(((0,1),(1,0)),(.5,.5),((.3,.7),(.3,.7)),4,.01)
        self.close(r["information_value"],0); self.close(r["mutual_information_nats"],0)
        self.assertTrue(r["reject_under_known_model_and_numeric_allowance"])
        t=known_signal_value(((.8,.9),(.2,.3)),(.5,.5),((1,0),(0,1)),4,.01)
        self.close(t["information_value"],0); self.assertGreater(t["mutual_information_nats"],.69)
        self.assertTrue(all(t["strict_margin_sufficient_by_signal"]))
        W["null_signals"]={"independent_voi":r["information_value"],"irrelevant_voi":t["information_value"],"irrelevant_mi":t["mutual_information_nats"]}

    def test_binary_signal_and_fee(self):
        rows=[]
        for eta in (0,1,4,8):
            r=known_signal_value(((0,1),(1,0)),(.5,.5),((.8,.2),(.2,.8)),eta)
            with localcontext() as ctx:
                ctx.prec=90; expected=dc((0,1),(.2,.8),eta)-dc((0,1),(.5,.5),eta)
            self.close(r["information_value"],expected); self.assertGreater(r["information_value"],0)
            paid=known_signal_value(((0,1),(1,0)),(.5,.5),((.8,.2),(.2,.8)),eta,r["gain_upper_bound"]+1e-6)
            self.assertTrue(paid["reject_under_known_model_and_numeric_allowance"])
            self.assertLess(paid["net_information_value"],0)
            rows.append({"eta":eta,"voi":r["information_value"],"upper":r["gain_upper_bound"],"paid_net":paid["net_information_value"]})
        W["noisy_binary"]=rows

    def test_decimal_policies_bounds_garbling(self):
        rng=random.Random(814031); cases=policies=0
        errors={"value":0.,"bound":0.,"tower":0.,"tilt":0.,"garbling":0.}
        for _ in range(12):
            a=[rng.randint(1,9) for _ in range(3)]; p=[v/sum(a) for v in a]; k=[]
            for h in range(3):
                a=[rng.randint(1,9) for _ in range(3)]; k.append([v/sum(a) for v in a])
            u=[[rng.randint(-4,20)/20 for h in range(3)] for a in range(3)]
            coarse=[[row[0]+.25*row[2],row[1]+.75*row[2]] for row in k]
            for eta in (0,1e-12,.5,4,8):
                r=known_signal_value(u,p,k,eta)
                with localcontext() as ctx:
                    ctx.prec=90; best,n=enum(u,p,k,eta); base=max(dc(row,p,eta) for row in u)
                err=max(abs(r["signal_value"]-float(best)),abs(r["baseline_value"]-float(base)))
                self.assertLessEqual(err,TOL); errors["value"]=max(errors["value"],err)
                self.close(r["flat_selected_policy_value"],best)
                for b in r["bounds"].values():
                    v=r["information_value"]-b; errors["bound"]=max(errors["bound"],v)
                    self.assertLessEqual(v,TOL)
                for name,a,b in (("tower",r["ignore_signal_value"],r["baseline_value"]),
                                 ("tilt",r["information_value"],r["gain_via_tilted_identity"])):
                    self.close(a,b); errors[name]=max(errors[name],abs(a-b))

                self.assertGreaterEqual(r["information_value"],-TOL)
                self.assertLessEqual(r["mean_posterior_tv"]**2,r["mutual_information_nats"]/2+TOL)
                if all(r["strict_margin_sufficient_by_signal"]): self.close(r["information_value"],0)
                t=known_signal_value(u,p,coarse,eta)
                gap=t["information_value"]-r["information_value"]
                self.assertLessEqual(gap,TOL); errors["garbling"]=max(errors["garbling"],gap)
                cases+=1; policies+=n
        W["decimal_and_garbling"]={"cases":cases,"full_policies":policies,"decimal_digits":90,"maximum_errors":errors}

    def test_tilted_random_baseline(self):
        r=known_signal_value(((0,1),(.1,0)),(.5,.5),((1,0),(0,1)),4)
        average=sum(p*g for p,g in zip(r["signal_probability"],r["conditional_improvements"]))
        self.assertEqual(r["baseline_action"],0); self.close(average,.05)
        self.assertGreater(r["information_value"],average+.04)
        self.close(r["information_value"],r["gain_via_tilted_identity"])
        W["ordinary_average_not_a_voi_bound"]={"true_voi":r["information_value"],"ordinary_mean":average,"tilted_mass":r["tilted_signal_probability"]}

    def test_independent_H_payoff_state_feedback(self):
        r=known_signal_value(((1,0,1,0),(0,1,0,1)),(.25,)*4,((1,0),(0,1),(1,0),(0,1)),4)
        target=signal_statistics((.5,.5),((.5,.5),(.5,.5)))
        self.close(target["mutual_information_nats"],0); self.close(r["signal_value"],1)
        self.assertGreater(r["information_value"],.8)
        W["target_vs_payoff_state"]={"I_H_signal":target["mutual_information_nats"],"I_omega_signal":r["mutual_information_nats"],"feedback_voi":r["information_value"]}

    def test_variable_eta_resolution_without_actions(self):
        rows=[]
        for es,et in ((2,8),(8,2),(4,4)):
            r=information_tree_value(((0,1),),(.5,.5),((1,0),(0,1)),es,et)
            self.close(r["action_adaptation_value"],0)
            self.close(r["total_information_value"],r["action_adaptation_value"]+r["information_tree_revaluation"])
            rows.append(r)
        self.assertGreater(rows[0]["total_information_value"],.19)
        self.assertLess(rows[1]["total_information_value"],-.19)
        self.close(rows[2]["total_information_value"],0)
        W["single_action_information_resolution"]=rows

    def test_computational_value_xor(self):
        xs=tuple(itertools.product((0,1),repeat=2)); ys=tuple(a^b for a,b in xs)
        best=max(sum(int(w1*a+w2*b+c>0)==y for (a,b),y in zip(xs,ys))
                 for w1,w2,c in itertools.product(range(-3,4),repeat=3))
        augmented=sum(int((a^b)-.5>0)==y for (a,b),y in zip(xs,ys))
        self.assertEqual(best,3); self.assertEqual(augmented,4)
        fee=.1; self.assertGreater(augmented/4-fee,best/4)
        mi=[]
        for y in ys:
            p=(1,0) if y==0 else (0,1)
            kernel=((1,0),(1,0)) if y==0 else ((0,1),(0,1))
            mi.append(signal_statistics(p,kernel)["mutual_information_nats"])
        self.assertEqual(mi,[0.]*4)
        W["computational_not_shannon"]={"affine_grid_max_correct":best,"total_inputs":4,
            "augmented_correct":augmented,"declared_feature_fee":fee,
            "net_gain":augmented/4-fee-best/4,"information_given_complete_input":mi,
            "note":"All-real affine impossibility proved by inequalities in document."}

    def test_small_information_small_eta(self):
        eps=1e-8; k=((.5+eps,.5-eps),(.5-eps,.5+eps))
        r=signal_statistics((.5,.5),k)
        with localcontext() as ctx:
            ctx.prec=90; p=dp((.5,.5)); kd=[dp(row) for row in k]
            mz=[sum(p[h]*kd[h][z] for h in range(2)) for z in range(2)]
            exact=sum(p[h]*kd[h][z]*(kd[h][z]/mz[z]).ln() for h in range(2) for z in range(2))
        self.close(r["mutual_information_nats"],exact,1e-28)
        limit=baseline_moment_bound(0,1,.5,1e-12,.1)
        self.close(limit,.1,1e-12); self.close(baseline_moment_bound(0,1,1,8,.7),0)
        W["small_information_and_eta"]={"information":r["mutual_information_nats"],"decimal_information":float(exact),"eta_small_bound":limit,"neutral_limit":.1}

    def test_external_errors_and_domain(self):
        r=rejection_with_external_errors(.01,.003,.002,.02)
        self.assertTrue(r["reject_under_supplied_assumptions"]); self.close(r["net_gain_upper_bound"],-.005)
        t=rejection_with_external_errors(.01,.03,.02,.02)
        self.assertFalse(t["reject_under_supplied_assumptions"])
        W["external_error_contract"]=[r,t]
        r=known_signal_value(((.1,.9),(.8,.2)),(.5,.5),((.8,.2,0),(.2,.8,0)),1)
        self.assertEqual(r["active_signals"],(0,1))
        invalid=(
            lambda:signal_statistics((.4,.4),((1,),(1,))),
            lambda:signal_statistics((.5,.5),((1,0),(1,))),
            lambda:signal_statistics((.5,.5),((-.1,1.1),(.5,.5))),
            lambda:known_signal_value(((float("nan"),1),),(.5,.5),((1,),(1,)),1),
            lambda:known_signal_value(((0,1),),(.5,.5),((1,),(1,)),-1),
            lambda:known_signal_value(((0,1),),(.5,.5),((1,),(1,)),1,-1),
            lambda:signal_statistics((1e-300,1),((1e-300,1),(.5,.5))))
        for fn in invalid:
            with self.assertRaises(ValueError):fn()
        W["domain"]={"invalid_rejected":len(invalid),"unreachable_signal_omitted":2}

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",required=True);args=ap.parse_args()
    start=time.perf_counter()
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Witnesses))
    root=Path(__file__).resolve().parent
    report={"schema":"finite-information-value-witness-v1","complete":result.wasSuccessful(),
        "tests":result.testsRun,"failures":len(result.failures),"errors":len(result.errors),
        "seconds":time.perf_counter()-start,"tolerance":TOL,"witnesses":W,
        "source_sha256":hashlib.sha256((root/"information_value.py").read_bytes()).hexdigest(),
        "verifier_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "belief_reference_sha256":hashlib.sha256((root/"belief_robustness.py").read_bytes()).hexdigest(),
        "limits":["Known finite model, not calibrated learned belief.",
                  "Floating checks, not outward-rounded certificates.",
                  "No training, GPU run or online deployment.",
                  "Common-eta bounds require a fixed payoff table and feasible actions."]}
    Path(args.output).write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:report[k] for k in ("complete","tests","failures","errors","seconds","source_sha256")}))
    return 0 if result.wasSuccessful() else 1

if __name__=="__main__":
    raise SystemExit(main())

