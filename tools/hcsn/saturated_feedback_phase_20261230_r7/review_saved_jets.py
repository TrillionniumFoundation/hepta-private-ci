"""Saved-jet derivative, endpoint-phase and relative-budget arithmetic only."""
import argparse,hashlib,json,math,time,uuid
from datetime import datetime,timezone
from fractions import Fraction as F
from pathlib import Path
FIELD_SHA="46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6"

def pair(values):
    assert len(values)==2
    lo,hi=map(F,values)
    assert lo<=hi
    return lo,hi

def display(value):
    return {"exact":str(value),"approximate_float_not_used_for_gate":float(value)}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--field",required=True)
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    output=Path(args.output)
    if output.exists(): raise FileExistsError("Preserve prior record")
    started=time.perf_counter()
    result={"schema":"hepta.hcsn.continuous-feedback-tail-phase.saved-arithmetic.v1",
      "execution_id":str(uuid.uuid4()),"utc":datetime.now(timezone.utc).isoformat(),
      "accepted":False,"checks":{},"leaves":[],"field_sha256":FIELD_SHA,
      "source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
      "new_financial_calls":0,"new_spatial_jet_calls":0,"new_first_passage_calls":0,
      "new_frequency_integrals":0,"new_stochastic_paths":0,"new_weight_writes":0}
    try:
        raw=Path(args.field).read_bytes()
        assert hashlib.sha256(raw).hexdigest()==FIELD_SHA
        field=json.loads(raw)
        assert field["status"]=="accepted" and field["degree"]==20
        assert len(field["patches"])==157
        maxima={1:F(0),2:F(0)}; terms=0
        cursor=F(0)
        for index,row in enumerate(field["patches"]):
            left,right=F(row["left"]),F(row["right"]);width=right-left
            assert cursor==left<right<=16
            cursor=right
            assert len(row["left_jet"])==21
            jets=[max(map(abs,pair(v))) for v in row["left_jet"]]
            remainder=max(map(abs,pair(row["next_derivative"])))
            bounds={}
            for order in (1,2):
                total=F(0)
                for k in range(order,21):
                    total+=F(math.factorial(k),math.factorial(k-order))*jets[k]*width**(k-order)
                    terms+=1
                total+=F(math.factorial(21),math.factorial(21-order))*remainder*width**(21-order)
                terms+=1
                bounds[str(order)]=display(total)
                maxima[order]=max(maxima[order],total)
            result["leaves"].append({"index":index,"left":str(left),"right":str(right),
                                     "ideal_spatial_derivative_upper":bounds})
        assert cursor==16
        lo,hi=pair(field["patches"][-1]["right_node"]["inclusion"])
        epsilon,D,L=F(1,10),F(8,25),F(16)
        result["checks"]["positive_ideal_terminal_field"]=0<lo<=hi<=1
        delta=F(field["maximum_error"])
        result["checks"]["original_uniform_field_bound"]=0<=delta<=F(1,10**12)
        kappa=2*epsilon*L/D*delta
        assert 0<=2*kappa<1
        rate_relative=kappa/(1-kappa)
        stationary_l1=2*kappa/(1-2*kappa)
        result["checks"]["rate_relative_2e_11"]=rate_relative<F(2,10**11)
        result["checks"]["stationary_l1_4e_11"]=stationary_l1<F(4,10**11)
        result["checks"]["complete_157_leaf_spatial_bounds"]=len(result["leaves"])==157 and all(v>0 for v in maxima.values())
        result["checks"]["fixed_arithmetic_term_count"]=terms==157*41
        result.update(accepted=all(result["checks"].values()),arithmetic_terms=terms,
            ideal_terminal_field=[str(lo),str(hi)],
            original_unbiased_tail_drift=[str(epsilon*lo),str(epsilon*hi)],
            original_unbiased_phase=("positive tail drift: finite event count, conditional on the declared saturated model"
                if result["checks"]["positive_ideal_terminal_field"] else "unconfirmed"),
            maximum_ideal_spatial_derivatives={str(k):display(v) for k,v in maxima.items()},
            delta_g=display(delta),centered_drift_kappa=display(kappa),
            centered_negative_phase_rate_relative_error_upper=display(rate_relative),
            centered_negative_phase_stationary_L1_upper=display(stationary_l1),
            derivative_scope="r=1 global Lipschitz including continuous constant extension; r=2 only inside [0,16]",
            limitations=["Uses saved interval-jet inclusions, not regenerated financial derivatives",
                "No frequency quadrature, field parameter derivative, root solution, HIA write or task result",
                "Relative rate and stationary bounds require same exact negative tail drift c and physical h"])
    except Exception as error:
        result["failure"]={"type":type(error).__name__,"message":str(error)}
    result["seconds"]=time.perf_counter()-started
    with output.open("x",encoding="utf-8") as handle:
        json.dump(result,handle,indent=2);handle.write("\n")
    print(json.dumps({k:v for k,v in result.items() if k!="leaves"}))
    return 0 if result["accepted"] else 1

if __name__=="__main__":
    raise SystemExit(main())
