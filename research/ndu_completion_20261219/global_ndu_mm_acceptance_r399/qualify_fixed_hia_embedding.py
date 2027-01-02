"""SOURCE_ONLY fixed 30-call coefficient embedding qualification.

Reference sums original per-atom f_rho(Y), M(Y) and Q(Y) directly.
It does not use the implementation's reduced mu/Q to reconstruct coordinates.
No model/native HIA call, optimizer, provider or physical owner is used.
"""
from dataclasses import dataclass, replace
from fractions import Fraction as F
from hashlib import sha256
from math import isqrt
import json

from cell_global_mm_adapter import Parameters
from cell_terminal_law import CommonContract, CostMode, EvaluationError, FrozenLaw
from cell_terminal_law import ObjectiveFamily, TerminalAtom

CORE_SHA = "ef33119f890c0e8f8d28df09780fcb72eda4546bc945996854cf2039b9047e3c"
U64 = (1 << 64) - 1
MENU = (
    "strict_equal", "strict_below", "strict_above", "nonzero_risk_exact_J",
    "two_errors_and_extra_debit", "quality_fee_side_ledger", "net_fee_reverses_rank",
    "unknown_fee_hold", "unknown_error_hold", "new_policy_identity",
    "new_execution_identity", "old_policy_identity", "root_above_64_noncontact",
    "weighted_original_atoms", "wide_valid_root", "linear_zero",
    "linear_negative", "beta_zero", "auxiliary_above_64", "wrong_root",
    "support_word_overflow", "uniform_addition_overflow", "bool_fixed_scale",
    "float_extra_debit", "bool_threshold", "fraction_input_257_bits",
    "fraction_intermediate_257_bits", "negative_offset", "small_nonzero_linear",
    "candidate_Q_257_bits_after_M",
)


@dataclass(frozen=True)
class Case:
    name: str
    baseline: FrozenLaw
    candidate: FrozenLaw
    parameters: Parameters
    fixed_scale: object
    extra_debit: object
    expected_kind: str
    expected_error: str = ""


def contract(quality=False):
    return CommonContract(
        ObjectiveFamily.GLOBAL_TERMINAL_EMPIRICAL_QUALITY if quality else
        ObjectiveFamily.GLOBAL_TERMINAL_NDU,
        CostMode.EXCLUDED_SIDE_LEDGER if quality else CostMode.SUBTRACT_DECLARED_FEES,
        b"FIXED_SYNTHETIC: ordered sample/count finite atoms, no population claim",
        b"FIXED_SYNTHETIC: terminal values supplied explicitly in original units",
        b"FIXED_SYNTHETIC: one explicit fee; quality mode uses a named side ledger",
        b"FIXED_SYNTHETIC: one common dimensionless objective unit",
        ("declared_fee",), (F(-2), F(0)))


def law(c, values, counts, version, *, fees=None, error=F(0), execution=None):
    fees = (F(0),) * len(values) if fees is None else fees
    atoms = tuple(TerminalAtom("sample-" + str(i), count, value, (fee,))
                  for i, (value, count, fee) in enumerate(zip(values, counts, fees)))
    return FrozenLaw(c, version, ("FIXED_SYNTHETIC_POLICY:" + version).encode(),
                     execution or ("FIXED_SYNTHETIC_EXECUTION:" + version).encode(),
                     atoms, EvaluationError("declared_finite_objective", error,
                                           None if error is None else b"explicit finite-law G error"))


def cases():
    c = contract()
    old, new = law(c, (F(-1),), (1,), "old"), law(c, (F(-3, 4),), (1,), "new")
    p = Parameters(F(1,4), F(1), F(-1), F(1), (F(1),F(1)), F(31,128))
    base = Case(MENU[0], old, new, p, 80, F(0), "numeric")
    rows = [base, replace(base, name=MENU[1], parameters=replace(p,threshold=p.threshold-F(1,1280))),
            replace(base, name=MENU[2], parameters=replace(p,threshold=p.threshold+F(1,1280)))]
    risk_old = law(c, (F(-2),F(0)), (1,1), "risk-old")
    risk_new = law(c, (F(-3,4),F(-3,4)), (1,1), "risk-new")
    risk_p = Parameters(F(1,4), F(1,3), F(-1), F(2), (F(2),F(2)), F(0))
    rows.append(Case(MENU[3],risk_old,risk_new,risk_p,480,F(0),"numeric"))
    rows.append(replace(base,name=MENU[4],parameters=replace(p,threshold=F(0)),
        baseline=replace(old,evaluation_error=EvaluationError(
            "declared_finite_objective",F(1,128),b"old error source")),
        candidate=replace(new,evaluation_error=EvaluationError(
            "declared_finite_objective",F(1,64),b"new error source")),
        extra_debit=F(1,32)))
    quality = contract(True)
    rows.append(Case(MENU[5],law(quality,(F(-1),),(1,),"old"),
        law(quality,(F(-3,4),),(1,),"new",fees=(F(1,2),)),
        replace(p,threshold=F(0)),80,F(0),"numeric"))
    rows.append(replace(base,name=MENU[6],parameters=replace(p,threshold=F(0)),
        candidate=law(c,(F(-3,4),),(1,),"new",fees=(F(1,2),))))
    rows.append(replace(base,name=MENU[7],candidate=law(c,(F(-3,4),),(1,),"new",fees=(None,)),
        expected_kind="hold",expected_error="UNKNOWN_COST_IN_NET_TERMINAL_LAW"))
    rows.append(replace(base,name=MENU[8],candidate=law(c,(F(-3,4),),(1,),"new",error=None),
        expected_kind="hold",expected_error="UNKNOWN_EVALUATION_ERROR"))
    rows.append(replace(base,name=MENU[9],candidate=replace(
        new,policy_version="new-v2",policy_declaration=b"same numbers, new policy")))
    rows.append(replace(base,name=MENU[10],candidate=replace(
        new,execution_declaration=b"same numbers, distinct execution declaration")))
    rows.append(replace(base,name=MENU[11],baseline=replace(
        old,policy_version="old-v2",policy_declaration=b"same numbers, distinct old policy")))
    rows.append(Case(MENU[12],risk_old,risk_new,replace(
        risk_p,delta=F(1,4224),scale=F(64),baseline_root=(F(65),F(65))),
        1024,F(0),"numeric"))
    rows.append(Case(MENU[13],law(c,(F(-2),F(-1),F(0)),(1,2,1),"weighted-old"),
        law(c,(F(-7,4),F(-3,4),F(0)),(1,2,1),"weighted-new"),
        replace(risk_p,delta=F(1,6)),1920,F(0),"numeric"))
    rows.append(replace(base,name=MENU[14],parameters=replace(
        p,threshold=F(0),baseline_root=(F(1),F(3,2)))))
    rows.append(replace(base,name=MENU[15],parameters=replace(p,beta=F(1),threshold=F(0))))
    rows.append(replace(base,name=MENU[16],fixed_scale=240,
                        parameters=replace(p,beta=F(2),threshold=F(0))))
    rows.append(replace(base,name=MENU[17],fixed_scale=240,
                        parameters=replace(p,beta=F(0),threshold=F(0))))
    refusals = [
        (MENU[18],dict(parameters=replace(p,scale=F(65))),"original auxiliary parameter domain"),
        (MENU[19],dict(baseline=risk_old,candidate=risk_new,
                      parameters=replace(risk_p,baseline_root=(F(1),F(1)))),
                      "root interval fails full actual-variance enclosure"),
        (MENU[20],dict(fixed_scale=1<<63,parameters=replace(p,threshold=F(0))),
                      "u64 scaled-word domain: support_Q"),
        (MENU[21],dict(fixed_scale=1<<60,parameters=replace(p,threshold=F(0))),
                      "uniform native checked-add u64 domain"),
        (MENU[22],dict(fixed_scale=True),"positive exact u64 scale required"),
        (MENU[23],dict(extra_debit=0.0),"exact Fraction required"),
        (MENU[24],dict(parameters=replace(p,threshold=True)),"exact Fraction required"),
        (MENU[25],dict(extra_debit=F(1,1<<256)),"fraction bit bound"),
        (MENU[26],dict(baseline=risk_old,candidate=risk_new,
                      parameters=replace(risk_p,delta=F(1,(1<<255)-1),
                                         baseline_root=(F(1),F(1<<128)))),
                      "fraction bit bound"),
    ]
    rows.extend(replace(base,name=name,expected_kind="refusal",expected_error=error,**changes)
                for name,changes,error in refusals)
    negative = replace(c,payoff_box=(F(-2),F(-1,2)))
    rows.append(replace(base,name=MENU[27],baseline=replace(old,contract=negative),
                        candidate=replace(new,contract=negative),parameters=replace(p,threshold=F(0))))
    rows.append(replace(base,name=MENU[28],
                        parameters=replace(p,beta=F(1),eta=-F(1)+F(1,1<<40),threshold=F(0))))
    numerator,denominator = (1<<127)+1,(1<<127)+3
    late_p = Parameters(F(1),F(1),F(0),F(1),(F(1),F(1)),F(0))
    rows.append(Case(MENU[29],law(c,(F(0),),(1,),"late-old"),
        law(c,(-F(numerator,denominator),),(1,),"late-new"),late_p,1,F(0),
        "refusal","fraction bit bound"))
    if tuple(row.name for row in rows) != MENU:
        raise ValueError("fixed exact 30-case menu")
    return tuple(rows)


def exact_sqrt(value):
    n,d = isqrt(value.numerator),isqrt(value.denominator)
    return F(n,d) if n*n==value.numerator and d*d==value.denominator else None


def canonical(value):
    if type(value) is F:
        return {"numerator":str(value.numerator),"denominator":str(value.denominator)}
    if type(value) in (tuple,list):
        return [canonical(x) for x in value]
    if type(value) is dict:
        return {k:canonical(v) for k,v in value.items()}
    if value is None or type(value) in (str,int,bool):
        return value
    raise ValueError("unexpected identity preimage type")


def digest(value):
    return sha256(json.dumps(canonical(value),sort_keys=True,separators=(",",":")).encode()).hexdigest()


def oracle(case):
    p,scale = case.parameters,F(case.fixed_scale)
    lo,hi = case.baseline.contract.payoff_box
    linear = 1+p.beta*p.eta/p.scale
    k = F(16,15)*linear
    offset = max(k*lo,k*hi)
    q_factor = 4*p.beta/p.scale
    records = {}
    for role,law_value in (("baseline",case.baseline),("candidate",case.candidate)):
        total = sum(atom.count for atom in law_value.atoms)
        atoms,mean,g,m_coord,q_coord = [],F(0),F(0),F(0),F(0)
        for atom in law_value.atoms:
            fee = (sum(atom.fees,F(0)) if law_value.contract.cost_mode is
                   CostMode.SUBTRACT_DECLARED_FEES else F(0))
            y,probability = atom.terminal-fee,F(atom.count,total)
            point_m,point_q = offset-k*y,q_factor*y*y
            point_g = y-p.beta/(2*p.scale)*(y-p.eta)*(y-p.eta)
            atoms.append({"sample":atom.sample_id,"count":atom.count,"p":probability,
                "terminal":atom.terminal,"fee_in_Y":fee,"Y":y,
                "point_M":point_m,"point_Q":point_q,"point_G_without_common_constant":point_g})
            mean += probability*y
            g += probability*point_g
            m_coord += probability*point_m
            q_coord += probability*point_q
        variance = sum((row["p"]*(row["Y"]-mean)*(row["Y"]-mean) for row in atoms),F(0))
        root = exact_sqrt(1+variance/p.delta)
        j = None if root is None else mean-p.beta*p.delta*(root-1)
        records[role] = {"atoms":atoms,"mean":mean,"variance":variance,"root":root,
            "J_exact_if_rational":j,"G_point_sum":g,"M":m_coord,"Q":q_coord}
    old,new = records["baseline"],records["candidate"]
    root_radius = max(abs(p.scale-x) for x in p.baseline_root)
    gap = p.beta/(2*p.scale)*((p.eta-old["mean"])**2+p.delta*root_radius**2)
    errors = case.baseline.evaluation_error.bound+case.candidate.evaluation_error.bound
    delta_g = new["G_point_sum"]-old["G_point_sum"]
    lower = delta_g-gap-errors-case.extra_debit-p.threshold
    floor = lambda x: x.numerator//x.denominator
    ceil = lambda x: -((-x.numerator)//x.denominator)
    words = (floor(scale*old["M"]),floor(scale*old["Q"]),
             ceil(scale*new["M"]),ceil(scale*new["Q"]),
             ceil(16*scale*(gap+errors+case.extra_debit+p.threshold)))
    surplus = 15*words[0]+2*words[1]-15*words[2]-2*words[3]-words[4]
    denominator = 16*scale
    m_support = max(offset-k*lo,offset-k*hi)
    q_support = q_factor*max(lo*lo,hi*hi)
    bound_m,bound_q = ceil(scale*m_support),ceil(scale*q_support)
    encoded_difference = F(15,16)*(old["M"]-new["M"])+F(1,8)*(old["Q"]-new["Q"])
    return {"method":"original-atom f_rho, M and Q sums; no reduced-moment coordinate reconstruction",
        "roles":records,"linear":linear,"k":k,"offset":offset,"q_factor":q_factor,
        "old_gap_upper":gap,"original_G_difference":delta_g,
        "encoded_G_difference":encoded_difference,"original_lower":lower,
        "words":words,"K":surplus,"denominator":denominator,
        "rounded_lower":F(surplus)/denominator,
        "rounding_loss":lower-F(surplus)/denominator,"strict_loss_bound":F(35)/denominator,
        "M_support":m_support,"Q_support":q_support,
        "support_total":15*bound_m+2*bound_q+words[4],
        "J_gain_exact_if_rational":None if old["J_exact_if_rational"] is None or
        new["J_exact_if_rational"] is None else new["J_exact_if_rational"]-old["J_exact_if_rational"]}


def late_prefix_oracle(case):
    p,t = (1<<127)+1,(1<<127)+3
    y = -F(p,t)
    if (len(case.baseline.atoms)!=1 or len(case.candidate.atoms)!=1 or
            case.baseline.atoms[0].terminal!=0 or case.candidate.atoms[0].terminal!=y):
        raise ValueError("fixed original late-prefix atoms")
    k,offset,q_factor = F(16,15),F(0),F(4)
    raw_second = y*y
    point_m,point_q = offset-k*y,q_factor*y*y
    original_gain = y-F(1,2)*y*y
    bits = lambda x:max(abs(x.numerator).bit_length(),x.denominator.bit_length())
    return {"method":"two original constant atoms; direct point f_rho and coordinates",
        "baseline_Y":F(0),"candidate_Y":y,"raw_second":raw_second,
        "linear_mean":k*y,"M":point_m,"Q":point_q,
        "original_G_difference":original_gain,"original_J_difference":y,
        "raw_second_bits":bits(raw_second),"original_G_bits":bits(original_gain),
        "M_bits":bits(point_m),"Q_bits":bits(point_q),
        "original_atom_rows":2,
        "scope":"Q is only an independent reference; candidate must refuse its 257-bit intermediate"}


def qualify(engine,retain,describe,report):
    report.update(menu=MENU,cases=[],candidate_calls=0,candidate_returns=0,
        candidate_refusals=0,adapter_entries=0,numeric_oracles=0,prefix_oracles=0,
        reference_atom_rows=0,prefix_reference_atom_rows=0)
    outputs = {}
    for index,case in enumerate(cases()):
        row = {"index":index,"name":case.name,"input":case,"entered":False,
            "returned":False,"result":None,"exception":None,"journal":{},"checks":[]}
        report["cases"].append(row)
        prefix = f"CASE_{index:02d}_{case.name}"
        retain(prefix+".INPUT.json",case)
        row["entered"] = True
        report["candidate_calls"] += 1
        error = None
        try:
            row["result"] = engine(case.baseline,case.candidate,case.parameters,
                                   case.fixed_scale,case.extra_debit,row["journal"])
            row["returned"] = True
            report["candidate_returns"] += 1
        except BaseException as caught:
            error = caught
            row["exception"] = describe(caught)
            report["candidate_refusals"] += 1
        report["adapter_entries"] += int(row["journal"].get("adapter_entered",False))
        retain(prefix+".CALL.json",row)
        def check(ok,label):
            row["checks"].append({"label":label,"passed":bool(ok)})
            if not ok:
                raise ValueError(case.name+": "+label)
        journal = row["journal"]
        check(journal["native_calls"]==0 and journal["policy_activation"] is False,
              "no native call or activation")
        check(len(journal["derived_operations"])<=128 and len(journal["integer_rounds"])<=7,
              "unchanged derived-prefix and rounding limits")
        if case.expected_kind=="refusal":
            check(type(error) is ValueError and str(error)==case.expected_error,"exact original refusal")
            check(journal["status"]=="REFUSED" and journal["first_error"] is not None,
                  "original refusal journal")
            check(row["exception"]["message_complete"] and row["exception"]["traceback_complete"],
                  "full original exception")
            check(journal["adapter_entered"] is (index not in (22,23,25)),
                  "precise original adapter entry boundary")
            if index==20:
                check(len(journal["integer_rounds"])==2 and
                      journal["integer_rounds"][-1]["rounded"]>U64,
                      "partial support_Q overflow retained without widening u64")
            if index==21:
                check(len(journal["integer_rounds"])==7 and
                      all(0<=x["rounded"]<=U64 for x in journal["integer_rounds"]) and
                      journal["bound_stages"]["support_total"]>U64,
                      "individual u64 words do not excuse checked-add overflow")
            if index==25:
                check(journal["maximum_fraction_bits"]==257,"input bit guard prefix")
            if index==26:
                inner=journal["adapter_journal"]["core_journal"]
                check(inner["maximum_fraction_bits"]==257 and
                      inner["current_operation"][0]=="mul","original core intermediate bit guard prefix")
            if index==29:
                reference=late_prefix_oracle(case)
                row["prefix_oracle"]=reference
                report["prefix_oracles"]+=1
                report["reference_atom_rows"]+=reference["original_atom_rows"]
                report["prefix_reference_atom_rows"]+=reference["original_atom_rows"]
                retain(prefix+".PREFIX_ORACLE.json",reference)
                coords=journal["coordinates"]["candidate"]
                check(journal["adapter_returned"] and journal["adapter_journal"]["core_returned"],
                      "original adapter and MM returned before coordinate refusal")
                check(journal["stage"]=="COORDINATES_candidate" and
                      journal["current_role"]=="candidate","exact unfinished candidate role")
                check(set(coords)=={"mean","raw_second","linear_mean","M"} and
                      coords["mean"]==reference["candidate_Y"] and
                      coords["raw_second"]==reference["raw_second"] and
                      coords["linear_mean"]==reference["linear_mean"] and
                      coords["M"]==reference["M"],"all successful candidate coordinate prefix retained")
                check(reference["raw_second_bits"]==255 and reference["original_G_bits"]==256 and
                      reference["M_bits"]<=256 and reference["Q_bits"]==257,
                      "late Q guard has a real independent 257-bit result")
                check(journal["maximum_fraction_bits"]==257 and
                      journal["current_operation"]==["mul","4",str(reference["raw_second"])],
                      "current failing operation retained")
                check(len(journal["integer_rounds"])==4 and
                      journal["derived_operations"][-1]["result"]==reference["M"] and
                      len(journal["derived_operations"])+1==journal["checked_operations"],
                      "successful op prefix ends at M without invented Q")
                check(journal["adapter_journal"]["core_result"]["surrogate_G_difference"]==
                      (reference["original_G_difference"],reference["original_G_difference"]),
                      "independent original point surrogate matches completed old core")
        else:
            check(error is None and row["returned"] and journal["status"]=="COMPLETE",
                  "complete original return")
            result=row["result"]
            for flag in ("native_gate_executed","actual_coverage_admitted","cost_ledger_admitted",
                         "policy_activation","parameter_update_performed","global_policy_optimum_claimed",
                         "coordinates_are_a_new_payoff_law"):
                check(result[flag] is False,"explicit false scope: "+flag)
            check(journal["combined_checked_operations"]<=8192,"unchanged combined work limit")
            if case.expected_kind=="hold":
                check(result["decision"]=="KEEP_UNRESOLVED" and result["reason"]==case.expected_error,
                      "original unknown preserved")
                check(result["words"] is None and journal["integer_rounds"]==[] and
                      journal["binding_preimage"] is None and
                      not journal["adapter_journal"]["core_entered"] and
                      journal["coefficients"]=={} and journal["coordinates"]=={},
                      "unknown has no core gate or coordinate binding")
            else:
                reference=oracle(case)
                row["oracle"]=reference
                report["numeric_oracles"]+=1
                report["reference_atom_rows"]+=sum(len(x["atoms"]) for x in reference["roles"].values())
                retain(prefix+".ORACLE.json",reference)
                for role in ("baseline","candidate"):
                    coord=journal["coordinates"][role]
                    check(coord["M"]==reference["roles"][role]["M"] and
                          coord["Q"]==reference["roles"][role]["Q"],
                          "independent original-atom coordinates: "+role)
                check(reference["encoded_G_difference"]==reference["original_G_difference"],
                      "pointwise coordinate score equals the original surrogate difference")
                for key,refkey in (("words","words"),("integer_surplus","K"),
                    ("adjusted_gain_minus_threshold_lower","rounded_lower"),
                    ("original_adjusted_gain_minus_threshold_lower","original_lower"),
                    ("actual_quantization_loss","rounding_loss"),
                    ("strict_quantization_loss_upper","strict_loss_bound")):
                    check(result[key]==reference[refkey],"independent reference: "+key)
                check(journal["bound_stages"]["support_total"]==reference["support_total"]<=U64,
                      "full support checked-add bound")
                check(0<=reference["rounding_loss"]<reference["strict_loss_bound"],
                      "strict directed rounding loss")
                check(result["host_exact_word_decision"]==(reference["K"]>0),"strict integer sign")
                check(result["decision"]==("CANDIDATE_MATHEMATICAL_ADVICE" if reference["K"]>0 else
                      "KEEP_NOT_CERTIFIED"),"mathematical advice only")
                check(result["binding_identity"]==digest(journal["binding_preimage"]),
                      "whole new binding preimage")
                check(journal["binding_preimage"]["original_comparison"]==
                      journal["adapter_journal"]["parameter_freeze_preimage"],"same original comparison")
                check(result["fixed_core_sha256"]==CORE_SHA and
                      result["all_native_checked_adds_fit"] is True and
                      result["finite_domain_only"] is True and result["asymptotic_claim"] is False,
                      "fixed original core and finite-domain-only scope")
                if reference["J_gain_exact_if_rational"] is not None:
                    check(reference["J_gain_exact_if_rational"]-case.extra_debit-case.parameters.threshold >=
                          reference["rounded_lower"],"original exact J dominates claimed lower")
                outputs[case.name]=result
                if index in (0,1,2):
                    deduction=(310,309,311)[index]
                    check(result["words"]==(64,80,48,45,deduction) and
                          result["integer_surplus"]==(0,1,-1)[index],"literal S80 strict boundary")
                if index==3:
                    check(reference["J_gain_exact_if_rational"]==F(1,3) and
                          result["words"]==(448,480,336,135,0) and
                          result["adjusted_gain_minus_threshold_lower"]==F(79,256),
                          "genuine nonzero-risk exact J example")
                if index==4:
                    check(result["words"]==(64,80,48,45,70) and
                          result["adjusted_gain_minus_threshold_lower"]==F(3,16),
                          "both evaluation errors and explicit debit counted")
                if index==6:
                    check(outputs[MENU[5]]["integer_surplus"]>0 and
                          result["integer_surplus"]<0 and result["words"]==(64,80,80,125,0),
                          "explicit net fees reverse quality ordering")
                if index in (9,10,11):
                    check(result["words"]==outputs[MENU[0]]["words"] and
                          result["binding_identity"]!=outputs[MENU[0]]["binding_identity"],
                          "same numbers preserve distinct policy, execution and old identities")
                if index==12:
                    check(reference["old_gap_upper"]==F(1,2162688) and
                          reference["roles"]["baseline"]["root"]==65 and case.parameters.scale==64 and
                          result["words"]==(1088,32,816,9,1),"root beyond64 and nonzero contact gap retained")
                if index==13:
                    check(result["words"]==(1792,1440,1456,1005,0) and
                          result["adjusted_gain_minus_threshold_lower"]==F(197,1024),
                          "nonuniform original atom weights")
                if index==14:
                    check(reference["old_gap_upper"]==F(1,32) and result["words"][-1]==40,
                          "loose valid root enclosure remains conservatively debited")
                if index==15:
                    check(reference["linear"]==0 and result["words"]==(0,320,0,180,0) and
                          case.parameters.scale/case.parameters.beta+case.parameters.eta-
                          case.baseline.contract.payoff_box[1]==0,
                          "zero linear coefficient and former h0 are valid")
                if index==16:
                    check(reference["linear"]==-1 and result["words"]==(256,1920,320,1080,0) and
                          case.parameters.scale/case.parameters.beta+case.parameters.eta-
                          case.baseline.contract.payoff_box[1]<0,
                          "negative coefficient and former negative h are valid")
                if index==17:
                    check(case.parameters.beta==0 and reference["q_factor"]==0 and
                          result["words"]==(256,0,192,0,0) and
                          reference["J_gain_exact_if_rational"]==F(1,4),
                          "beta0 needs no division by beta and retains original mean objective")
                if index==27:
                    check(reference["offset"]==F(-2,5) and
                          result["words"]==(32,80,16,45,0) and
                          all(atom["point_M"]>=0 for role in reference["roles"].values()
                              for atom in role["atoms"]),"negative offset still has nonnegative coordinates")
                if index==28:
                    check(reference["linear"]==F(1,1<<40) and
                          reference["old_gap_upper"]==F(1,1<<81) and
                          result["words"]==(0,320,1,180,1) and
                          result["adjusted_gain_minus_threshold_lower"]==F(33,160),
                          "small linear coefficient avoids former affine amplification")
        retain(prefix+".CHECKS.json",row["checks"])
    totals=(report["candidate_calls"],report["candidate_returns"],report["candidate_refusals"],
            report["adapter_entries"],report["numeric_oracles"],report["prefix_oracles"],
            report["reference_atom_rows"],report["prefix_reference_atom_rows"])
    if totals!=(30,20,10,27,18,1,46,2):
        raise ValueError("fixed actual call/oracle menu differs: "+str(totals))
    report["passed"]=True
    return report
