"""Independent held-out arithmetic/composition and editing qualification."""

import argparse
import copy
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import subprocess
import sys
import time

import numpy as np

from typed_knowledge import KnowledgeBank, Quantity, build_default_bank, Candidate
from pft_constraints import solve_protected_edit


def main(output):
    if sys.flags.optimize:
        raise RuntimeError("qualification requires enabled assertions")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    here = Path(__file__).resolve().parent
    protocol = dict(schema="hepta.hcsn.typed-knowledge.qualification.v1", seed=20261227,
                    conversion_cases=1400, operator_cases_per_skill=96, composition_cases=512,
                    normalized_error_limit=2e-12, edit_sequence_length=128,
                    construction_samples=0, optimizer_steps=0, gpu_weight_updates=0,
                    comparison="explicit typed algebra and exact dictionary formulas, no language benchmark")
    (output / "PROTOCOL.json").write_text(json.dumps(protocol, indent=2) + "\n")
    bank = build_default_bank()
    initial = bank.snapshot()
    (output / "initial_snapshot.json").write_text(json.dumps(initial, indent=2) + "\n")
    np.save(output / "initial_weights.npy", bank.weights, allow_pickle=False)
    errors = dict(conversion=0.0, operators=0.0, composition=0.0, edited_composition=0.0)
    counts = dict(conversion=0, operators=0, composition=0, edited_composition=0)
    traces = []

    def check(group, actual, expected):
        error = abs(float(actual) - float(expected)) / (1 + abs(float(expected)))
        errors[group] = max(errors[group], error)
        counts[group] += 1
        if error > protocol["normalized_error_limit"]:
            raise AssertionError((group, actual, expected, error))

    rng = np.random.default_rng(protocol["seed"])
    groups = [
        {"second":(F(1),F(0)), "millisecond":(F(1,1000),F(0)), "microsecond":(F(1,1000000),F(0)), "minute":(F(60),F(0)), "hour":(F(3600),F(0))},
        {"metre":(F(1),F(0)), "centimetre":(F(1,100),F(0)), "millimetre":(F(1,1000),F(0)), "kilometre":(F(1000),F(0))},
        {"joule":(F(1),F(0)), "watt_hour":(F(3600),F(0)), "kilowatt_hour":(F(3600000),F(0))},
        {"bit":(F(1),F(0)), "byte":(F(8),F(0)), "kibibyte":(F(8192),F(0)), "mebibyte":(F(8388608),F(0))},
        {"kelvin":(F(1),F(0)), "celsius":(F(1),F(27315,100)), "fahrenheit":(F(5,9),F(45967,180))},
        {"metre_per_second":(F(1),F(0)), "kilometre_per_hour":(F(5,18),F(0))},
        {"hertz":(F(1),F(0)), "per_minute":(F(1,60),F(0))},
    ]
    for i in range(protocol["conversion_cases"]):
        g = groups[i % len(groups)]
        names = list(g)
        source, target = (names[int(rng.integers(len(names)))] for _ in range(2))
        x = F(int(rng.integers(-100000, 100001)), 997)
        a,b = g[source]; c,d = g[target]
        check("conversion", bank.convert(float(x), source, target), (a*x+b-d)/c)

    references = [
        ("energy", ("watt","second"), lambda a,b:a*b),
        ("power", ("joule","second"), lambda a,b:a/b),
        ("speed", ("metre","second"), lambda a,b:a/b),
        ("distance", ("metre_per_second","second"), lambda a,b:a*b),
        ("acceleration", ("metre_per_second","second"), lambda a,b:a/b),
        ("force", ("kilogram","metre_per_second_squared"), lambda a,b:a*b),
        ("area", ("metre","metre"), lambda a,b:a*b),
        ("volume", ("square_metre","metre"), lambda a,b:a*b),
        ("pressure", ("newton","square_metre"), lambda a,b:a/b),
        ("charge", ("ampere","second"), lambda a,b:a*b),
        ("voltage", ("watt","ampere"), lambda a,b:a/b),
        ("resistance", ("volt","ampere"), lambda a,b:a/b),
        ("kinetic_energy", ("kilogram","metre_per_second"), lambda a,b:a*b*b/2),
        ("hazard_exposure", ("hertz","second"), lambda a,b:a*b),
        ("resource_usage", ("resource_per_second","second"), lambda a,b:a*b),
        ("budget_margin", ("resource","resource","resource"), lambda a,b,c:a-b-c),
        ("deadline_slack", ("second","second","second"), lambda a,b,c:a-b-c),
        ("execution_cost", ("second","joule","resource"), lambda a,b,c:a/20+b/500+c/10),
        ("discounted_value", ("utility","utility","utility"), lambda a,b,c:a+F(19,20)*b-c/4),
    ]
    for name, units, reference in references:
        for _ in range(protocol["operator_cases_per_skill"]):
            v = [F(int(rng.integers(1,100001)),997) for unit in units]
            result = bank.apply(name, *(bank.quantity(float(x), u) for x,u in zip(v,units)))
            check("operators", result.si_value, reference(*v))

    nodes = [dict(id="energy", skill="energy", args=["power","dt"]),
             dict(id="usage", skill="resource_usage", args=["rate","dt"]),
             dict(id="cost", skill="execution_cost", args=["dt","energy","usage"]),
             dict(id="margin", skill="budget_margin", args=["limit","spent","usage"])]
    fixtures = []
    for _ in range(protocol["composition_cases"]):
        raw = [int(rng.integers(1,100001)) for _ in range(5)]
        ms, mw, rate_num, limit_num, spent_num = raw
        dt, power, rate = F(ms,1000), F(mw,1000), F(rate_num,10000)
        limit, spent = F(limit_num,100), F(spent_num,100)
        inputs = dict(dt=bank.quantity(ms,"millisecond"), power=bank.quantity(mw/1000000,"kilowatt"),
                      rate=bank.quantity(float(rate),"resource_per_second"), limit=bank.quantity(float(limit),"resource"),
                      spent=bank.quantity(float(spent),"resource"))
        expected = dict(energy=power*dt, usage=rate*dt, cost=dt/20+power*dt/500+rate*dt/10,
                        margin=limit-spent-rate*dt)
        result = bank.execute(nodes, inputs)
        for name, value in expected.items():
            check("composition", result[name].si_value, value)
        fixtures.append((inputs, expected, (dt,power,rate)))
    candidate = bank.propose_edit({"execution_cost":[0,.08,.003,.15]})
    assert candidate.accepted and bank.snapshot() == initial
    bank.adopt(candidate, expected_generation=0)
    for inputs, expected, (dt,power,rate) in fixtures:
        result = bank.execute(nodes, inputs)
        check("edited_composition", result["cost"].si_value, F(2,25)*dt+F(3,1000)*power*dt+F(3,20)*rate*dt)
        for name in ("energy","usage","margin"):
            check("edited_composition", result[name].si_value, expected[name])
    bank.rollback(initial, expected_generation=1)
    assert np.array_equal(bank.weights, KnowledgeBank.restore(initial).weights)

    names = ["sensor_tick", "sensor_length", "execution_cost", "discounted_value"]
    for i in range(protocol["edit_sequence_length"]):
        name = names[i % 4]
        values = [[.01*(1+(i+1)/1000),0,0,0], [.001*(1+(i+1)/1000),0,0,0],
                  [0,.05+(i+1)/10000,.002,.1], [0,1,.8+(i%19)/100,-.25]][i%4]
        before = bank.snapshot(); old = bank.weights
        candidate = bank.propose_edit({name:values})
        assert candidate.accepted and bank.snapshot() == before
        bank.adopt(candidate, expected_generation=bank.generation)
        index = bank.names.index(name)
        assert np.array_equal(np.delete(old,index,axis=1), np.delete(bank.weights,index,axis=1))
        assert np.array_equal(bank.coefficients(name), np.array(values))
        restored = KnowledgeBank.restore(json.loads(json.dumps(bank.snapshot())))
        assert restored.snapshot() == bank.snapshot()
        traces.append(dict(edit=i, key=name, generation=bank.generation, parent_identity=before["model_identity"],
                           model_identity=bank.model_identity, changed_scalars=int(np.count_nonzero(old != bank.weights)),
                           untouched_columns_bitwise_equal=True))

    final_weights = []
    disjoint = {"sensor_tick":[.0125,0,0,0], "sensor_length":[.00125,0,0,0],
                "execution_cost":[0,.08,.003,.15], "discounted_value":[0,1,.97,-.4]}
    for order in itertools.permutations(names):
        b = build_default_bank()
        for name in order:
            b.adopt(b.propose_edit({name:disjoint[name]}), b.generation)
        final_weights.append(b.weights)
    assert all(np.array_equal(w,final_weights[0]) for w in final_weights)

    pft = []
    eye = np.eye(5); w = np.zeros((2,5))
    h = np.column_stack((eye[:,1]+eye[:,2],eye[:,1]-eye[:,2]))
    delta, info = solve_protected_edit(w,eye[:,[0,3,4]],h,[[3,-1],[5,1]])
    expected_delta = np.array([[0,1,2,0,0],[0,3,2,0,0]])
    assert delta is not None and np.max(np.abs(delta-expected_delta)) < 1e-12
    pft.append(dict(case="coupled_keys_minimum_norm", **info))
    for name,k,h,t,accepted in [
        ("duplicate_inconsistent",eye[:,[0]],eye[:,[1,1]],[[1,2],[3,3]],False),
        ("duplicate_consistent",eye[:,[0]],eye[:,[1,1]],[[1,1],[3,3]],True),
        ("full_protection",eye,eye[:,[1]],[[1],[2]],False),
        ("below_rank_resolution",eye[:,[0]],(eye[:,0]+1e-16*eye[:,1])[:,None],[[1],[2]],False),
        ("resolved_small_direction",eye[:,[0]],(eye[:,0]+1e-4*eye[:,1])[:,None],[[1],[2]],True),
    ]:
        delta, info = solve_protected_edit(w,k,h,t)
        assert (delta is not None) == accepted
        pft.append(dict(case=name, **info))

    rejects = []
    def reject(name, call):
        before = bank.snapshot()
        try:
            call()
        except (ValueError, TypeError, OverflowError, KeyError):
            assert before == bank.snapshot()
            rejects.append(name)
        else:
            raise AssertionError("invalid operation was accepted: "+name)
    reject("boolean_quantity",lambda:bank.quantity(True,"second"))
    reject("nonfinite_quantity",lambda:bank.quantity(float("inf"),"second"))
    reject("unknown_unit",lambda:bank.quantity(1,"invented_unit"))
    reject("dimension_conversion",lambda:bank.convert(1,"second","joule"))
    reject("boolean_dimension",lambda:Quantity(1,(True,)+(0,)*9))
    reject("zero_division",lambda:bank.apply("power",bank.quantity(1,"joule"),bank.quantity(0,"second")))
    reject("negative_cost_duration",lambda:bank.apply("execution_cost",bank.quantity(-1,"second"),bank.quantity(1,"joule"),bank.quantity(0,"resource")))
    reject("wrong_skill_dimensions",lambda:bank.apply("energy",bank.quantity(1,"metre"),bank.quantity(1,"second")))
    reject("cyclic_plan",lambda:bank.execute([dict(id="a",skill="energy",args=["a","dt"])],{"dt":bank.quantity(1,"second")}))
    reject("immutable_fact_edit",lambda:bank.propose_edit({"second":[2,0,0,0]}))
    reject("boolean_coefficients",lambda:bank.propose_edit({"sensor_tick":[True,0,0,0]}))
    reject("invalid_price",lambda:bank.propose_edit({"execution_cost":[0,-1,0,0]}))
    for field,value in [("generation",True),("snapshot_sha256","0"*64),("dimension_names",[True]*10)]:
        bad=copy.deepcopy(bank.snapshot()); bad[field]=value
        reject("snapshot_"+field,lambda bad=bad:KnowledgeBank.restore(bad))
    candidate = bank.propose_edit({"execution_cost":[0,.1,.002,.1]})
    reject("boolean_adoption_generation",lambda:bank.adopt(candidate,True))
    reject("stale_adoption",lambda:bank.adopt(candidate,bank.generation-1))
    altered=json.loads(candidate.payload);altered["candidate_identity"]="0"*64
    reject("altered_candidate",lambda:bank.adopt(Candidate(True,json.dumps(altered,sort_keys=True,separators=(",",":")).encode(),{}),bank.generation))
    protected=bank.propose_edit({"execution_cost":[0,.123,.002,.1]},protected_names=bank.names)
    assert not protected.accepted and protected.payload is None
    pft.append(dict(case="named_key_exact_conflict",**protected.diagnostics))

    final = bank.snapshot()
    (output / "final_snapshot.json").write_text(json.dumps(final,indent=2)+"\n")
    np.save(output / "final_weights.npy",bank.weights,allow_pickle=False)
    code="import json,sys;from typed_knowledge import KnowledgeBank;b=KnowledgeBank.restore(json.load(sys.stdin));print(json.dumps(b.snapshot(),sort_keys=True,separators=(',',':')))"
    child=subprocess.run([sys.executable,"-c",code],cwd=here,input=json.dumps(final),text=True,capture_output=True,check=True)
    assert json.loads(child.stdout)==final
    result=dict(protocol=protocol,passed=True,entries=len(bank.names),stored_scalars=int(bank.weights.size),
                nonzero_scalars=int(np.count_nonzero(bank.weights)),raw_weight_bytes=bank.weights.nbytes,
                normalized_max_errors=errors,comparison_counts=counts,edit_sequence=traces,
                disjoint_edit_orders=len(final_weights),pft_cases=pft,rejected_operations=rejects,
                cold_subprocess_snapshot_equal=True,rollback_weights_bitwise_equal=True,
                construction_and_evaluation_torch_imported="torch" in sys.modules,
                role_scope="typed numeric skills shared by callers; no canonical CellOwner integration claimed here",
                exact_baseline="Fraction arithmetic for unit conversions/operators and direct composed formulas; equivalent numeric answers, no speed or broad-knowledge superiority claimed",
                source_hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in here.glob("*.py")},
                numpy_version=np.__version__,python_version=sys.version)
    (output / "QUALIFICATION.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k not in ("edit_sequence","pft_cases","source_hashes")},indent=2))


if __name__ == "__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--output",required=True)
    main(parser.parse_args().output)
