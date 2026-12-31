"""Independent saved-record arithmetic review; no financial evaluation."""
import hashlib,json,math,time,uuid,zipfile
from datetime import datetime,timezone
from fractions import Fraction as F
from pathlib import Path

ROOT=Path(__file__).resolve().parent
ARCHIVE_SHA="6885d5672f34f99cad0fa997674742313ffe9abb7bf6b59670fcd0c2ff556f42"
FIELD_SHA="46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6"
RESULTS_SHA="199ede83c488c61c2aa275ccb005c03a8b916ff29471d466008618c93e27a492"

def enclosure(pair):
    assert len(pair)==2
    lo,hi=map(F,pair)
    assert lo<=hi
    return lo,hi

def real(value):
    assert type(value) is float and math.isfinite(value)
    return F.from_float(value)

def review_patch(row):
    left,right=F(row["left"]),F(row["right"])
    width=right-left
    assert width==F(16,1<<row["depth"]) and 0<=left<right<=16
    assert (left/width).denominator==1
    p=list(map(real,row["taylor_coefficients"]))
    q=list(map(real,row["q_coefficients"]))
    assert len(p)==21 and len(q)==19 and len(row["left_jet"])==21
    coefficient_error=F(0)
    for k,(value,pair) in enumerate(zip(p,row["left_jet"])):
        lo,hi=enclosure(pair)
        coefficient_error+=max(abs(value-width**k*lo),abs(value-width**k*hi))
    lo,hi=enclosure(row["next_derivative"])
    remainder=width**21*max(abs(lo),abs(hi))
    beta=coefficient_error+remainder
    errors=[]
    nodes=[]
    for x,node in zip((left,right),(row["left_node"],row["right_node"])):
        assert F(node["x"])==x
        value=real(node["value"])
        lo,hi=enclosure(node["inclusion"])
        error=max(abs(value-lo),abs(value-hi))
        assert F(node["error"])==error and error<=F(1,10**14)
        errors.append(error);nodes.append(value)
    qerror=sum((abs(q[k]+sum(p[k+2:],F(0))) for k in range(19)),F(0))
    norm=sum(map(abs,nodes),F(0))+sum(map(abs,q),F(0))
    floating=F(64,2**53-64)*(1+norm)+F(1,2**900)
    computed={"coefficient_error":coefficient_error,"taylor_remainder":remainder,
              "beta":beta,"node_error":max(errors),"q_rounding":qerror,
              "coefficient_norm":norm,"floating_error":floating,
              "total":2*beta+max(errors)+qerror/4+floating}
    assert computed=={k:F(v) for k,v in row["error_terms"].items()}
    admitted=beta<=F(1,10**13) and norm<=2**32 and computed["total"]<=F(1,10**12)
    assert (row["status"]=="accepted")==admitted
    assert row["status"] in ("accepted","subdivide")
    return computed

def main():
    started=time.perf_counter(); cpu=time.process_time()
    result={"execution_id":str(uuid.uuid4()),"utc":datetime.now(timezone.utc).isoformat(),
            "scope":"Saved interval arithmetic, coefficient identities, and full binary-tree coverage only",
            "new_financial_calls":0,"new_interval_oracle_calls":0,"new_solver_calls":0,
            "source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "accepted":False,"attempts_completed":0,"error_term_identities":0}
    try:
        archive=(ROOT/"IDEAL_HX_FIELD_R4_V1.zip").read_bytes()
        assert hashlib.sha256(archive).hexdigest()==ARCHIVE_SHA
        with zipfile.ZipFile(ROOT/"IDEAL_HX_FIELD_R4_V1.zip") as z:
            raw=z.read("science/FIELD.json")
            assert raw==z.read("science/BUILD.json")
            assert hashlib.sha256(raw).hexdigest()==FIELD_SHA
            results=z.read("science/RESULTS.json")
            assert hashlib.sha256(results).hexdigest()==RESULTS_SHA
            f=json.loads(raw); science=json.loads(results)
        assert f["schema"]=="hcsn.ideal_hx_uniform_field.v1" and f["status"]=="accepted"
        assert f["degree"]==20 and F(f["tolerance"])==F(1,10**12)
        assert f["admission"]["accepted"] is True and science["accepted"] is True
        assert all(c["passed"] is True for c in science["checks"]) and len(science["checks"])==12
        expected=tuple(map(F.from_float,(.08,.02,.23,.6,.27,.01,1.,6.39,61.68)))
        assert tuple(map(F,f["base_ratios"]))==expected
        attempts={}
        for row in f["attempts"]:
            key=(F(row["left"]),F(row["right"]))
            assert key not in attempts
            error=review_patch(row)
            attempts[key]=(row,error)
            result["attempts_completed"]+=1
            result["error_term_identities"]+=len(error)
        pending=[(F(0),F(16),0)];visited=[];accepted=[]
        while pending:
            left,right,depth=pending.pop()
            row,error=attempts[(left,right)]
            assert row["depth"]==depth
            visited.append((left,right))
            if row["status"]=="accepted": accepted.append((left,right))
            else:
                middle=(left+right)/2
                pending.extend(((left,middle,depth+1),(middle,right,depth+1)))
        assert len(set(visited))==len(attempts)==313
        leaves=f["patches"]
        assert len(leaves)==len(accepted)==157
        cursor=F(0);previous=None;maximum=F(0);real_maximum=F(0)
        for row in leaves:
            left,right=F(row["left"]),F(row["right"])
            assert left==cursor and row["status"]=="accepted"
            assert row==attempts[(left,right)][0] and (left,right) in accepted
            assert F(row["left_node"]["x"])==left and F(row["right_node"]["x"])==right
            if previous is not None:
                assert row["left_node"]["value"].hex()==previous.hex()
            previous=row["right_node"]["value"];cursor=right
            error=attempts[(left,right)][1]
            maximum=max(maximum,error["total"])
            real_maximum=max(real_maximum,error["total"]-error["floating_error"])
        assert cursor==16 and maximum==F(f["maximum_error"])<F(2,10**13)
        assert leaves[0]["left_node"]["value"]==-1.
        result.update(accepted=True,leaves=157,subdivided_attempts=156,complete_cover=[0,16],
                      maximum_error=str(maximum),real_polynomial_error_upper=str(real_maximum),
                      twelve_science_checks_retained=True,FIELD_BUILD_byte_equal=True,
                      artifact_sha256={"archive":ARCHIVE_SHA,"field":FIELD_SHA,"results":RESULTS_SHA},
                      source_commit="bfaa82c4aab297a397be453ef85e55054c0016ed")
    except Exception as error:
        result["failure"]={"type":type(error).__name__,"message":str(error)}
    result["seconds"]=time.perf_counter()-started
    result["cpu_seconds"]=time.process_time()-cpu
    result["limitations"]=["Does not regenerate analytic jets or reference values",
        "Relies on previously reviewed interval inclusion and fixed-BASE proof",
        "Does not qualify shooting, reset, parameter gradients, or training"]
    (ROOT/"ROOT_SAVED_FIELD_REVIEW.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result))
    return 0 if result["accepted"] else 1

if __name__=="__main__":
    raise SystemExit(main())
