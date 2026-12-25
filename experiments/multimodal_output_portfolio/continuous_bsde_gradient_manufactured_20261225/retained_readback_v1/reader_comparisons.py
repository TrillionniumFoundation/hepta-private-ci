"""Recompute only reductions/comparisons of retained objects, with original numerical gates."""
import math
from reader_io import NAMES,KINDS,GRIDS,THETA,STEPS,WORK,require,same,vec_same,err,bound,strict_json
def complex_value(v):return complex(v["real"],v["imag"])
def inspect_references(a,report):
    plans=[("references/continuous_"+k,k,None) for k in KINDS]
    plans += [("grids/M%d/%s/finite_reference"%(m,k),k,m) for m in GRIDS for k in KINDS]
    plans += [("references/third_moment_credit","external",None)]
    returned={};terms_count=0;derivative_terms=0
    for label,kind,grid in plans:
        report.event("reference_reduction_attempt",label=label)
        before=a.j(label+"/BEFORE_LOG.json");ret=a.j(label+"/RETURN.json")["result"]
        require(before["input"]==list(THETA) and before["context"]==.7 and
                before["criterion"]==kind and before["grid"]==grid,"saved reference input")
        require(ret["kind"]==kind and ret["grid"]==grid,"reference owner")
        degree=3 if label.endswith("third_moment_credit") else (1 if kind=="ndu" else 2)
        require(ret["terminal_power"]==degree and ret["finite_fourier_degree"]==3*degree,
                "reference finite degree")
        alpha=.5*degree;same(ret["alpha"],alpha,"reference risk amplitude")
        terms=before["terms"];dterms=before["derivative_terms"]
        require([r["mode"] for r in terms]==list(range(-3*degree,3*degree+1)) and
                len(dterms)==6 and all(len(r)==len(terms) for r in dterms),"finite retained terms")
        for r in terms:
            z=complex_value(r["coefficient"])*complex_value(r["multiplier"])
            saved=complex_value(r["term"])
            same(z.real,saved.real,"saved complex product real")
            same(z.imag,saved.imag,"saved complex product imaginary")
        total=complex(math.fsum(complex_value(r["term"]).real for r in terms),
                      math.fsum(complex_value(r["term"]).imag for r in terms))
        saved_total=complex_value(before["total"])
        same(total.real,saved_total.real,"term sum real");same(total.imag,saved_total.imag,"term sum imaginary")
        factor=math.exp(-alpha*ret["reward"]*1.0);moment=factor*total.real
        same(moment,before["moment"],"reference before-log moment")
        same(moment,ret["moment"],"reference returned moment")
        tr,tp=math.tanh(THETA[3]),math.tanh(THETA[5])
        reward_jac=(0.,0.,0.,.05*(1-tr*tr),0.,-.04*tp*(1-tp*tp))
        mg=[factor*math.fsum(complex_value(z).real for z in dterms[k])-
            alpha*1.0*reward_jac[k]*moment for k in range(6)]
        vec_same(mg,before["moment_gradient"],"retained reference derivative-term reduction")
        vec_same(mg,ret["moment_gradient"],"reference gradient endpoint")
        vec_same([-z/(alpha*moment) for z in mg],ret["utility_gradient"],"reference utility gradient")
        same(-math.log(moment)/alpha,ret["utility"],"reference scalar log")
        same(factor*total.imag,ret["imaginary_residual"],"reference imaginary residual")
        require(abs(ret["imaginary_residual"])<=8e-11,"original conjugate residual gate")
        returned[label]=ret;terms_count+=len(terms);derivative_terms+=sum(map(len,dterms))
        report.event("reference_reduction_verified",label=label,terms=len(terms))
    require(terms_count==119 and derivative_terms==714,"retained term counts")
    return returned,{"references":11,"retained_complex_terms":terms_count,
                    "retained_complex_derivative_terms":derivative_terms}
def inspect_comparisons(a,report,traces,adjoints,refs):
    result=a.result;grid_rows=[];gradient_rows=[];maxima={
        "finite_value_error":0.,"tangent_adjoint_error":0.,"tangent_finite_error":0.,
        "continuous_value_absolute_error":0.,"continuous_gradient_absolute_error":0.,"FD_error":0.}
    for m in GRIDS:
        for kind in KINDS:
            prefix="grids/M%d/%s"%(m,kind);saved=a.j(prefix+"/COMPARISONS.json")
            values=saved["values"];derivatives=saved["derivatives"]
            numerical=traces[prefix+"/forward"]["result"];adj=adjoints[prefix+"/adjoint"]
            ref=refs[prefix+"/finite_reference"];continuous=refs["references/continuous_"+kind]
            require(values["grid"]==m and values["kind"]==kind and values["numeric"]==numerical and
                    values["adjoint"]==adj and values["finite_reference"]==ref and
                    values["continuous_reference"]==continuous,"saved comparison links")
            for field in ("moment","utility"):
                finite=err(numerical[field],ref[field]);con=abs(numerical[field]-continuous[field])
                same(finite,values["value_errors"][field]["finite"],"finite value error")
                same(con,values["value_errors"][field]["continuous"],"continuous value error")
                require(finite<=8e-11 and con<=4/(m*m),"unchanged original value gates")
                maxima["finite_value_error"]=max(maxima["finite_value_error"],finite)
                maxima["continuous_value_absolute_error"]=max(maxima["continuous_value_absolute_error"],con)
            require(len(derivatives)==6,"six gradient rows")
            for k,row in enumerate(derivatives):
                require(row["coordinate"]==k and row["parameter"]==NAMES[k] and
                        row["grid"]==m and row["kind"]==kind,"gradient coordinate identity")
                for field in ("moment_gradient","utility_gradient"):
                    v=row[field]
                    for name,wanted in (("tangent",numerical[field][k]),("adjoint",adj[field][k]),
                                        ("finite",ref[field][k]),("continuous",continuous[field][k])):
                        same(v[name],wanted,"gradient comparison source")
                    ea,ef,ec=err(v["tangent"],v["adjoint"]),err(v["tangent"],v["finite"]),abs(v["tangent"]-v["continuous"])
                    same(ea,v["tangent_adjoint_error"],"reported tangent/transpose residual")
                    same(ef,v["tangent_finite_error"],"reported finite residual")
                    same(ec,v["continuous_abs_error"],"reported continuous residual")
                    require(ea<=2e-11 and ef<=8e-11 and ec<=16/(m*m),"unchanged original derivative gates")
                    maxima["tangent_adjoint_error"]=max(maxima["tangent_adjoint_error"],ea)
                    maxima["tangent_finite_error"]=max(maxima["tangent_finite_error"],ef)
                    maxima["continuous_gradient_absolute_error"]=max(maxima["continuous_gradient_absolute_error"],ec)
            grid_rows.append(values);gradient_rows.extend(derivatives)
    require(result["grid_results"]==grid_rows and result["gradient_comparisons"]==gradient_rows,
            "RESULT gradient/value rows match original comparison files")
    fd=[]
    for k in range(6):
        for hi,h in enumerate(STEPS):
            for kind in KINDS:
                path="fd/d%d/h%d/%s/PAIR.json"%(k,hi,kind);row=a.j(path)
                minus=traces["fd/d%d/h%d/minus/%s"%(k,hi,kind)]["result"]
                plus=traces["fd/d%d/h%d/plus/%s"%(k,hi,kind)]["result"]
                good=traces["grids/M32/%s/forward"%kind]["result"]["utility_gradient"][k]
                central=(plus["utility"]-minus["utility"])/(2*h);e=err(good,central)
                require(row["minus"]==minus and row["plus"]==plus and row["kind"]==kind and
                        row["coordinate"]==k and row["step_index"]==hi and row["parameter"]==NAMES[k],
                        "saved FD links/identity")
                same(row["step"],h,"FD fixed step");same(row["central"],central,"FD saved subtraction")
                same(row["good"],good,"FD tangent endpoint");same(row["good_error"],e,"FD residual")
                require(e<=3e-8,"unchanged original FD gate");maxima["FD_error"]=max(maxima["FD_error"],e)
                fd.append(row)
    require(result["finite_differences"]==fd and len(fd)==24,"complete FD row matching")
    omissions=[];negative_summary=[]
    for omission in NAMES:
        for kind in KINDS:
            row=a.j("omissions/%s/%s/FD_WITNESSES.json"%(omission,kind))
            bad=adjoints["omissions/%s/%s"%(omission,kind)]
            require(row["kind"]==kind and row["omission"]==omission and row["bad"]==bad,"bad reverse owner")
            witnesses=row["witnesses"];pairs=[x for x in fd if x["kind"]==kind]
            require(len(witnesses)==len(pairs)==12,"all omission pairs")
            exposed=[]
            for w,f in zip(witnesses,pairs):
                for key,value in f.items():require(w[key]==value,"omission references existing FD")
                coordinate=f["coordinate"];value=bad["utility_gradient"][coordinate]
                bad_error=err(value,f["central"]);threshold=max(10*f["good_error"],1e-7)
                same(w["bad"],value,"bad gradient endpoint");same(w["bad_error"],bad_error,"bad residual")
                same(w["required_bad_error_above"],threshold,"fixed negative threshold")
                require(w["exposes_omission"] is (bad_error>threshold),"negative decision replay from saved values")
                if coordinate==NAMES.index(omission):exposed.append(w["exposes_omission"])
            require(any(exposed),"original designated-coordinate omission gate")
            negative_summary.append({"kind":kind,"omission":omission,"witnesses":12,"designated_exposed":True})
            omissions.append(row)
    require(result["omissions"]==omissions,"RESULT complete 144 omission witnesses")
    report.event("all_saved_comparisons_verified",grid_rows=8,gradient_coordinates=48,
                 FD_comparisons=24,omissions=12,omission_witnesses=144,maxima=maxima)
    return {"maxima":maxima,"gradient_coordinates":48,"FD_comparisons":24,
            "omission_witnesses":144,"negative_controls":negative_summary}
def inspect_credit_and_guards(a,report,refs):
    result=a.result;first=refs["references/continuous_ndu"]
    second=refs["references/continuous_external"];third=refs["references/third_moment_credit"]
    w=a.j("CREDIT_WITNESS.json");require(w==result["credit_witness"],"credit duplicated original")
    require(w["first"]==first and w["second"]==second and w["third"]==third,"credit reference binding")
    undo=math.exp(.5*first["reward"]*1.)
    one=undo*second["moment"]/first["moment"];two=undo*third["moment"]/second["moment"]
    same(w["ndu_credit_expectation"],one,"first normalized credit")
    same(w["external_credit_expectation"],two,"second normalized credit")
    same(w["expectation_gap"],two-one,"credit expectation gap")
    same(w["ndu_value"],first["utility"],"NDU witness value")
    same(w["external_ce"],second["utility"],"external witness value")
    require(two-one>1e-8 and first["utility"]-second["utility"]>1e-8,"unchanged credit gates")
    gate=result["external_moment_gate"]
    require(gate=={"threshold":1.0,"actual_continuous_reference":second["moment"],
                  "feasible":second["moment"]<=1.0,"optimization_performed":False},"fixed external diagnostic")
    expected_labels=["length","bool_parameter","nan_parameter","inf_parameter","parameter_box",
       "parameter_string","nan_context","context_box","bool_context","small_grid","other_grid",
       "bool_grid","kind","owner","shape","omission","work_quota","raw_quota"]
    require([r["label"] for r in result["refusals"]]==expected_labels,"18 fixed refusals")
    for row in result["refusals"]:
        require(row==a.j("refusals/"+row["label"]+".json"),"original refusal row")
        wanted="ResourceError" if row["label"] in ("work_quota","raw_quota") else "AdmissionError"
        require(row["exception"]==row["expected_exception"]==wanted and row["before"]==row["after"],
                "refused before kernel work")
    rw=result["pure_raw_write_qualification"];require(rw["status"]=="passed","short-write gate")
    attempts=accepted=0
    for label,plan,prefix,progress,returned,error in [
       ("partial",[2,1,3],"616263646566",[2,1,3],6,None),
       ("zero",[2,0],"6162",[2],None,"OSError"),
       ("exception",[2,"exception"],"6162",[2],None,"OSError")]:
        row=a.j("raw_write_qualification/"+label+".json")
        require(row in rw["cases"] and row["case"]==label and row["plan"]==plan and
                row["input_hex"]=="616263646566" and row["accepted_hex"]==prefix and
                row["progress"]==progress and row["returned"]==returned,"saved fake-writer trace")
        require((None if row["error"] is None else row["error"]["class"])==error,"fake-writer exception")
        require(row["scientific_kernel_calls"]==0 and len(row["calls"])==len(plan),"fake call accounting")
        attempts+=len(row["calls"]);accepted+=len(bytes.fromhex(prefix))
    require(rw["case_count"]==3 and rw["virtual_write_attempts"]==attempts==7 and
            rw["virtual_accepted_bytes"]==accepted==10,"pure fake write totals")
    report.event("credit_negative_diagnostic_and_guards_verified",credit_gap=two-one,
          external_feasible=gate["feasible"],refusals=18,pure_write_cases=3)
    return {"credit_gap":two-one,"NDU":first["utility"],"external_CE":second["utility"],
            "external_constraint_diagnostic":gate,"refusals":18,"pure_write_cases":3,
            "pure_virtual_write_attempts":attempts,"pure_virtual_accepted_bytes":accepted}
def inspect_journal(a,report):
    rows=[strict_json(x) for x in a.data["science/data/journal.jsonl"].splitlines()]
    counts={};previous={k:0 for k in WORK};completed=dict(previous)
    for i,row in enumerate(rows):
        require(row["sequence"]==i,"original journal sequence")
        event=row["event"];counts[event]=counts.get(event,0)+1
        if "counts" in row:
            s=row["counts"]
            require(set(s["counts"])==set(WORK) and set(s["completed"])==set(WORK),"journal work keys")
            for k in WORK:
                x,y=s["counts"][k],s["completed"][k]
                require(previous[k]<=x<=WORK[k] and completed[k]<=y<=x,"monotone entered/completed work")
            previous=s["counts"];completed=s["completed"]
    expected={"created":1,"reference_entered":11,"reference_return_retained":11,
              "forward_entered":56,"forward_return_retained":56,"forward_prefix":182,
              "adjoint_entered":20,"adjoint_return_retained":20}
    require(counts==expected and len(rows)==357,"complete original call/prefix journal")
    work=a.result["work"]
    require(work["counts"]==work["completed"]==WORK and sum(work["math_counts"].values())==40096,
            "exact original complete work")
    require(a.result["status"]=="passed" and a.result["matrix_counts"]==
       {"grids":8,"finite_gradient_coordinates_per_quantity":48,"fd_scalar_comparisons":24,
        "omission_pairs":12,"omission_fd_witnesses":144,"refusals":18},"original complete matrix")
    report.event("original_journal_verified",rows=len(rows),events=counts,work=work)
    return {"journal_rows":len(rows),"events":counts,"work":work}
