"""Frozen eight-law qualification with independent direct-atom references."""
from dataclasses import asdict
from fractions import Fraction as F
from joint_moment_state import Atom, Moments, reduce_atoms, evaluate, difference_bound

CASES = (
    ("J01", 1, "1/4", ((1,0,"1","0"),(1,0,"1/2","1/4")),
     (("3/4",),("5/8",),("1/16",),"1/8","1/32"),
     ((("-1",),("-7/8","25/32","1/64")),
      (("0",),("-1/8","1/32","1/64")), (("-1/2",),("-1/2","1/4","0")))),
    ("J02", 1, "1/4", ((1,0,"1","1/4"),(1,0,"1/2","0")),
     (("3/4",),("5/8",),("1/8",),"1/8","1/32"),
     ((("-1",),("-7/8","29/32","9/64")),
      (("0",),("-1/8","1/32","1/64")), (("-1/2",),("-1/2","5/16","1/16")))),
    ("J03", 2, "0", ((1,0,"1","0"),(1,1,"1","0")),
     (("1/2","1/2"),("1/2","1/2"),("0","0"),"0","0"),
     ((("-1","0"),("-1/2","1/2","1/4")), (("0","-1"),("-1/2","1/2","1/4")),
      (("-1","-1"),("-1","1","0")), (("0","0"),("0","0","0")))),
    ("J04", 2, "0", ((1,0,"1","0"),(2,0,"1","0"),(3,1,"1","0")),
     (("1/2","1/2"),("1/2","1/2"),("0","0"),"0","0"),
     ((("-1","0"),("-1/2","1/2","1/4")), (("0","-1"),("-1/2","1/2","1/4")),
      (("-1","-1"),("-1","1","0")), (("0","0"),("0","0","0")))),
    ("J05", 1, "0", ((1,0,"1/4","0"),(1,0,"3/4","0")),
     (("1/2",),("5/16",),("0",),"0","0"),
     ((("-1",),("-1/2","5/16","1/16")), (("-1/2",),("-1/4","5/64","1/64")),
      (("0",),("0","0","0")))),
    ("J06", 1, "0", ((1,0,"0","0"),(6,0,"1/2","0"),(1,0,"1","0")),
     (("1/2",),("5/16",),("0",),"0","0"),
     ((("-1",),("-1/2","5/16","1/16")), (("-1/2",),("-1/4","5/64","1/64")),
      (("0",),("0","0","0")))),
    ("J07", 2, "1/4", ((2,0,"0","1/4"),(2,1,"1","0"),(0,1,"1","1/4")),
     (("0","1/2"),("0","1/2"),("0","0"),"1/8","1/32"),
     ((("-1","0"),("-1/8","1/32","1/64")), (("0","0"),("-1/8","1/32","1/64")),
      (("0","-1"),("-5/8","17/32","9/64")), (("-1","-1"),("-5/8","17/32","9/64")))),
    ("J08", 4, "1/4", ((1,0,"1","0"),(1,1,"3/4","1/4"),
                        (1,2,"1/2","1/8"),(1,3,"0","1/4")),
     (("1/4","3/16","1/8","0"),("1/4","9/64","1/16","0"),
      ("0","3/64","1/64","0"),"5/32","9/256"),
     ((("-1","-1","-1","-1"),("-23/32","157/256","99/1024")),
      (("0","0","0","0"),("-5/32","9/256","11/1024")),
      (("-1","0","-1/2","0"),("-15/32","81/256","99/1024")))),
)

RISK_REFERENCES = (
    ("J01", ("-1",), "1/80", "3/2", "-561/640", "-561/1280"),
    ("J02", ("-1",), "1/80", "7/2", "-565/640", "-565/1280"),
    ("J05", ("-1",), "1/9", "5/4", "-73/144", "-73/288"),
    ("J06", ("-1",), "1/9", "5/4", "-73/144", "-73/288"),
    ("J08", ("-1","-1","-1","-1"), "11/1280", "7/2", "-1483/2048", "-1483/4096"),
    ("J08", ("0","0","0","0"), "11/1280", "3/2", "-1611/10240", "-1611/20480"),
    ("J08", ("-1","0","-1/2","0"), "11/1280", "7/2", "-971/2048", "-971/4096"),
)


def require(condition, label):
    if not condition:
        raise ValueError(label)


def direct_reference(atoms, values):
    total = sum(atom.count for atom in atoms)
    probabilities = tuple(F(atom.count, total) for atom in atoms)
    payoffs = tuple(atom.discount * values[atom.next_state] - atom.fee for atom in atoms)
    mean = sum((p*y for p,y in zip(probabilities,payoffs)), F(0))
    second = sum((p*y*y for p,y in zip(probabilities,payoffs)), F(0))
    variance = sum((p*(y-mean)*(y-mean) for p,y in zip(probabilities,payoffs)), F(0))
    return dict(probabilities=probabilities, payoffs=payoffs,
                mean=mean, second=second, variance=variance)


def qualify(report):
    report.update(status="STARTED", first_error=None, current_case=None,
                  calls_entered=0, calls_returned=0, expected_refusals=0,
                  direct_references=0, exact_risk_references=0,
                  h_calls=0, model_calls=0, provider_calls=0,
                  rows=[], candidate_calls=[], error_bounds=[], risk_rows=[],
                  structural_checks=[], profiles=[])
    laws, results, references = {}, {}, {}

    def call(label, function, args, refusal=None):
        journal = {}
        report["current_case"] = label
        report["calls_entered"] += 1
        call_row = dict(label=label, journal=journal, returned_value=None,
                        returned_value_recorded=False)
        report["candidate_calls"].append(call_row)
        try:
            result = function(*args, journal)
        except ValueError as error:
            if refusal is None or str(error) != refusal:
                raise
            require(journal["status"] == "REFUSED", "expected refusal journal")
            report["expected_refusals"] += 1
            return None
        report["calls_returned"] += 1
        call_row["returned_value"] = asdict(result)
        call_row["returned_value_recorded"] = True
        require(refusal is None, "invalid input accepted: " + label)
        require(journal["status"] == "COMPLETE", "incomplete candidate journal")
        return result

    try:
        for name, dimension, fee, raw_atoms, raw_moments, raw_rows in CASES:
            atoms = tuple(Atom(n,j,F(g),F(c)) for n,j,g,c in raw_atoms)
            moments = call(name + ":reduce", reduce_atoms,
                           (atoms, dimension, F(1), F(fee)))
            m,a,b,c0,d0 = raw_moments
            expected = Moments(F(1), F(fee), tuple(map(F,m)), tuple(map(F,a)),
                               tuple(map(F,b)), F(c0), F(d0))
            require(moments == expected, "literal moment reference: " + name)
            laws[name] = (atoms, moments)
            row = dict(id=name, atoms=[asdict(a) for a in atoms],
                       moments=asdict(moments), evaluations=[])
            report["rows"].append(row)
            for raw_v, raw_expected in raw_rows:
                values = tuple(map(F,raw_v))
                label = name + ":" + ",".join(raw_v)
                observed = call(label, evaluate, (moments, values))
                reference = direct_reference(atoms, values)
                report["direct_references"] += 1
                actual = (observed.mean, observed.second, observed.variance)
                require(actual == tuple(map(F,raw_expected)), "literal payoff reference: " + label)
                require(actual == tuple(reference[k] for k in ("mean","second","variance")),
                        "direct centered-variance reference: " + label)
                results[name,values] = observed
                references[name,values] = reference
                row["evaluations"].append(dict(values=values, observed=asdict(observed),
                                                direct=reference, literal=raw_expected))
        require(laws["J03"][1] == laws["J04"][1], "split-count invariance")
        require(laws["J05"][1] == laws["J06"][1], "different-law equal moments")
        left_support = {a.discount for a in laws["J05"][0] if a.count}
        right_support = {a.discount for a in laws["J06"][0] if a.count}
        require(left_support.isdisjoint(right_support), "disjoint gamma supports")
        report["structural_checks"].append(dict(name="equal_moments_disjoint_laws",
                                                 total_variation=F(1)))
        for name, raw_v, delta, root, expected_f, expected_u in RISK_REFERENCES:
            values, delta, root = tuple(map(F,raw_v)), F(delta), F(root)
            value = results[name,values]
            require(root >= 0 and root*root == 1 + value.variance/delta,
                    "independent exact square root")
            risk = value.mean - F(1,4)*delta*(root-1)
            require(risk == F(expected_f) and risk/2 == F(expected_u), "literal risk and linear H")
            report["exact_risk_references"] += 1
            report["risk_rows"].append(dict(id=name,values=values,delta=delta,beta=F(1,4),
                                            sqrt=root,F=risk,H_2u_root=risk/2))

        def marginal(atoms, field):
            total, out = sum(a.count for a in atoms), {}
            for atom in atoms:
                value = getattr(atom, field)
                out[value] = out.get(value, F(0)) + F(atom.count,total)
            return out
        require(all(marginal(laws["J01"][0],k) == marginal(laws["J02"][0],k)
                    for k in ("next_state","discount","fee")), "equal three marginals")
        first, second = results["J01",(F(-1),)], results["J02",(F(-1),)]
        require(first.mean == second.mean and second.variance-first.variance == F(1,8),
                "correlation-only variance gap")
        require(F("-561/1280")-F("-565/1280") == F(1,320), "correlation-only root gap")
        report["structural_checks"].append(dict(name="same_marginals_different_joint_risk",
                                                 variance_gap=F(1,8),linear_root_gap=F(1,320)))
        bound_specs = (
            ("E01","J01","J02",("-5/4","0","0","1/8","1/8","1/64")),
            ("E02","J05","J06",("-1","0","0","0","0","0")),
            ("E03","J03","J07",("-5/4","0","5/8","5/4","65/32","225/256")),
        )
        risk_map = {(r["id"],r["values"]):r for r in report["risk_rows"]}
        for label, left, right, literal in bound_specs:
            bound = call(label, difference_bound,
                         (laws[left][1],laws[right][1],(F(-1),F(0)),F(1,4)))
            require(tuple(asdict(bound).values()) == tuple(map(F,literal)), "literal error bound")
            center = (bound.payoff_lower+bound.payoff_upper)/2
            comparisons = []
            for (name,values), lr in references.items():
                if name != left or (right,values) not in references:
                    continue
                rr = references[right,values]
                centered = lambda ref: sum((p*(y-center)**2 for p,y in
                                            zip(ref["probabilities"],ref["payoffs"])), F(0))
                mean_gap, variance_gap = abs(lr["mean"]-rr["mean"]), abs(lr["variance"]-rr["variance"])
                second_gap = abs(centered(lr)-centered(rr))
                require(mean_gap <= bound.mean_error and second_gap <= bound.centered_second_error
                        and variance_gap <= bound.variance_error, "direct centered error bounds")
                item = dict(values=values,mean_gap=mean_gap,centered_second_gap=second_gap,
                            variance_gap=variance_gap)
                if (left,values) in risk_map and (right,values) in risk_map:
                    l,r = risk_map[left,values], risk_map[right,values]
                    require(l["delta"] == r["delta"], "same risk contract")
                    item["risk_gap"] = abs(l["F"]-r["F"])
                    require(item["risk_gap"] <= bound.risk_function_error, "exact risk error bound")
                comparisons.append(item)
            report["error_bounds"].append(dict(id=label,left=left,right=right,
                                                bound=asdict(bound),comparisons=comparisons))
        bad_atoms = (
            ("R01",(Atom(1,0,F(1),F(0)),Atom(0,0,F(1),F(1,2))),1,"atom outside declared support"),
            ("R02",(Atom(1,0,F(2),F(0)),),1,"atom outside declared support"),
            ("R03",(Atom(1,1,F(1),F(0)),),1,"next state index bound"),
            ("R04",(Atom(0,0,F(1),F(0)),),1,"zero total count"),
            ("R05",(Atom(1,0,F(1),F(-1,4)),),1,"atom outside declared support"),
            ("R06",(Atom(-1,0,F(1),F(0)),),1,"nonnegative integer count bound"),
            ("R07",(Atom(1_000_000,0,F(1),F(0)),Atom(1,0,F(1),F(0))),1,"total count bound"),
            ("R08",(Atom(1,0,F(1,1<<257),F(0)),),1,"fraction bit bound"),
            ("R11",(Atom(True,0,F(1),F(0)),),1,"nonnegative integer count bound"),
            ("R12",(Atom(1,0,F(1),F(0)),)*65,1,"finite atom count bound"),
            ("R13",(Atom(1,0,F(1),F(0)),),9,"state dimension bound"),
        )
        for label, atoms, dimension, message in bad_atoms:
            call(label, reduce_atoms, (atoms,dimension,F(1),F(1,4)),message)
        invalid_psd = Moments(F(1),F(0),(F(1,2),),(F(3,4),),(F(0),),F(0),F(0))
        call("R09",evaluate,(invalid_psd,(F(-1),)),"discount second moment support bound")
        invalid_variance = Moments(F(1),F(0),(F(1,2),),(F(0),),(F(0),),F(0),F(0))
        call("R10",evaluate,(invalid_variance,(F(-1),)),
             "negative variance: supplied moments lack a valid witness")
        call("R14",evaluate,(laws["J01"][1],(F(-5),)),"continuation outside [-4,4]")
        call("R15",difference_bound,(laws["J01"][1],laws["J02"][1],(F(-1),F(0)),F(5)),
             "value box or beta outside fixed bounds")
        for label, rho, lam, gamma, fee, reward, value_bound, beta, expected_l in (
                ("P01","1","0","1","1/4","0","1/2","1/4","1/2"),
                ("P02","2","1","1","1/4","1/4","1/2","1","1/2"),
                ("P03","1","0","0","1/4","0","1/8","4","0")):
            rho,lam,gamma,fee,reward,value_bound,beta = map(
                F,(rho,lam,gamma,fee,reward,value_bound,beta))
            delta, slope = F(1), 1+rho-lam
            payoff_bound = gamma*value_bound+fee
            require(0 <= lam < rho and gamma < slope and value_bound > 0, "profile positivity")
            require(beta*payoff_bound <= 1 and (slope-gamma)*value_bound >= fee+delta*reward,
                    "two-domain sufficient inequalities")
            require(gamma/slope == F(expected_l), "literal contraction")
            report["profiles"].append(dict(id=label,delta=delta,rho=rho,lam=lam,
                                            gamma=gamma,fee=fee,reward_bound=reward,
                                            value_bound=value_bound,beta=beta,
                                            payoff_bound=payoff_bound,slope_lower=slope,
                                            contraction=gamma/slope,nonlinear_H_executed=False))
        require((len(report["rows"]),report["calls_entered"],report["calls_returned"],
                 report["expected_refusals"],report["direct_references"],
                 report["exact_risk_references"],len(report["error_bounds"]),
                 len(report["profiles"])) == (8,53,38,15,27,7,3,3), "fixed qualification cardinality")
        require(sum(len(r["comparisons"]) for r in report["error_bounds"]) == 10,
                "fixed direct error comparisons")
        completed = [r["journal"] for r in report["candidate_calls"] if r["journal"]["status"] == "COMPLETE"]
        report["accepted_arithmetic_operations"] = sum(j["checked_operations"] for j in completed)
        report["maximum_accepted_fraction_bits"] = max(j["maximum_fraction_bits"] for j in completed)
        for row in report["candidate_calls"]:
            journal = row["journal"]
            require(all(journal[k] == 0 for k in ("model_calls","provider_calls","H_calls","budget_mutations")),
                    "external effect forbidden")
            require(journal["physical_law_admitted"] is False and journal["policy_activation"] is False,
                    "physical scope preserved")
        report.update(status="PASS",current_case=None)
        return report
    except BaseException as error:
        report.update(status="FAILED", first_error={"type":type(error).__name__,"message":str(error)})
        raise

