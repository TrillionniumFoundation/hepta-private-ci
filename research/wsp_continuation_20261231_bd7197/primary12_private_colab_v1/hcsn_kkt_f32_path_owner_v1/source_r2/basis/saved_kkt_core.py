"""Saved HCSN L1/L2 witnesses only. Definition-only; no proposer or file IO.
A separate source-bound owner must supply the pinned, closed original journal.
No original checker/builder is imported. No field rounding or quality claim.
"""
import re
from fractions import Fraction

DIM = 12
ROWS = 379
INPUT_BITS = 4096
WORK_BITS = 524288
DECIMAL_CHARS = 1234
ORIGINAL_RUN = "wsp-bd719729-primary12-private-colab-v1"
KINDS = ("MIN_ORIGINAL_POSTERIOR_L1", "MIN_PARENT_POSTERIOR_WEIGHTED_L2")
SUPPORTS = (
 ("a_nonnegative_2","a_nonnegative_3","a_nonnegative_4","a_nonnegative_7","a_nonnegative_8",
  "protected_24020021","protected_24220023","protected_24220104","protected_24420013",
  "protected_24420067","protected_24420084","protected_24420093"),
 ("a_nonnegative_2","a_nonnegative_3","a_nonnegative_7","a_nonnegative_8",
  "protected_24020001","protected_24020014","protected_24220023","protected_24220078",
  "protected_24220104","protected_24420008","protected_24420067"))
PARENT_SHA = "e003236f2fa032efb1db42c48a240243e7f4369ff77161ad1554c90fae6f87f5"
CURRENT_SHA = "3dfc665db84401ec4be1fa951dea92995fb979526baad6a189a269b7d065b4ff"
_STARTED = False

def need(ok, message):
    if not ok:
        raise ValueError(message)

class Arithmetic:
    def __init__(self, emit, due):
        need(callable(emit) and callable(due), "Bound owner callbacks")
        self.emit, self.due = emit, due
        self.counts = dict(rational_inputs=0, completed_add=0, completed_multiply=0,
                          completed_divide=0, mathematical_records=0,
                          anchor_rows=0, point_rows=0, complementarity=0,
                          stationarity=0, objective_pairs=0)
        self.peak = 0
    def checked(self, x, input_value=False):
        need(type(x) is Fraction, "Exact rational")
        peak = max(abs(x.numerator).bit_length(), x.denominator.bit_length())
        self.peak = max(self.peak, peak)
        need(peak <= (INPUT_BITS if input_value else WORK_BITS),
             "NOT_CHECKED_RATIONAL_SIZE_LIMIT")
        return x
    def parse(self, obj):
        need(type(obj) is dict and set(obj)=={"numerator","denominator"}, "Rational wire schema")
        a,b=obj["numerator"],obj["denominator"]
        need(type(a) is str and type(b) is str and
             len(a)<=DECIMAL_CHARS and len(b)<=DECIMAL_CHARS and
             re.fullmatch(r"-?(?:0|[1-9][0-9]*)",a) and a!="-0" and
             re.fullmatch(r"[1-9][0-9]*",b), "Canonical bounded rational strings")
        n,d=int(a),int(b)
        need(max(abs(n).bit_length(),d.bit_length())<=INPUT_BITS, "Input rational bit bound")
        x=Fraction(n,d)
        need(x.numerator==n and x.denominator==d, "Original reduced rational wire")
        self.counts["rational_inputs"]+=1
        need(self.counts["rational_inputs"]<=5017, "Fixed rational input count cap")
        return self.checked(x,True)
    def vector(self, value):
        need(type(value) is list and len(value)==DIM, "Twelve saved coordinates")
        return tuple(self.parse(x) for x in value)
    def add(self,a,b):
        z=self.checked(a+b);self.counts["completed_add"]+=1;return z
    def mul(self,a,b):
        z=self.checked(a*b);self.counts["completed_multiply"]+=1;return z
    def div(self,a,b):
        need(b!=0,"Nonzero exact denominator")
        z=self.checked(a/b);self.counts["completed_divide"]+=1;return z
    def total(self, values):
        value=Fraction()
        for x in values:value=self.add(value,x)
        return value
    def dot(self,a,b):
        need(len(a)==len(b),"Dot dimension")
        return self.total(self.mul(x,y) for x,y in zip(a,b))
    def out(self, event, value):
        self.due()
        self.emit(event, value)
        self.counts["mathematical_records"]+=1
        need(self.counts["mathematical_records"]<=1186, "Fixed mathematical record cap")

def qwire(x):
    need(type(x) is Fraction,"Exact output rational")
    return {"numerator_hex":hex(x.numerator),"denominator_hex":hex(x.denominator)}

def record_at(records, ordinal, event):
    need(type(records) is list and len(records)==223,"Exactly original223 records")
    r=records[ordinal-1]
    need(type(r) is dict and r.get("ordinal")==ordinal and
         r.get("event")==event and r.get("execution_id")==ORIGINAL_RUN and
         r.get("schema")=="hepta.primary12-private.event.v1","Fixed saved event identity")
    need(type(r.get("payload")) is dict,"Saved payload")
    return r["payload"]

def load_domain(records, a):
    payload=record_at(records,53,"HCSN_DOMAIN")
    need(payload.get("representation")=="hcsn" and
         payload.get("parent_payload_sha256")==PARENT_SHA and
         payload.get("current_payload_sha256")==CURRENT_SHA,"Original parent/current identities")
    d=payload.get("domain")
    need(type(d) is dict and set(d)=={
      "schema","rows","a0","cost","hessian_diagonal","old_cost","original_old24_words",
      "original_contract_rows","finite_word_hull_rows","original_protected_rows",
      "caller_provenance_authenticated","actual_readout_checked",
      "physical_candidate_materialized","scientific_execution_admitted"} and
      d["schema"]=="hepta.primary12.domain.v1","Closed original domain schema")
    need(d["original_contract_rows"]==367 and d["finite_word_hull_rows"]==12 and
         d["original_protected_rows"]==354,"Original379 partition")
    for k in ("caller_provenance_authenticated","actual_readout_checked",
              "physical_candidate_materialized","scientific_execution_admitted"):
        need(d[k] is False,"No producer authority upgrade")
    words=d["original_old24_words"]
    need(type(words) is list and len(words)==48 and
         all(type(x) is int and 0<=x<2**32 for x in words),"Saved48 old words")
    anchor,cost,hessian=(a.vector(d[k]) for k in ("a0","cost","hessian_diagonal"))
    old_cost=a.parse(d["old_cost"])
    need(all(x>=0 for x in anchor) and all(x>0 for x in cost+hessian) and
         0<=old_cost<=4,"Named positive costs/diagonal and original anchor")
    raw_rows=d["rows"]
    need(type(raw_rows) is list and len(raw_rows)==ROWS,"All379 saved rows")
    source_rows=payload.get("source_rows")
    need(type(source_rows) is list and len(source_rows)==354,"Original source-role metadata")
    rows=[];names=set();ids=set();indices=set()
    maximum=Fraction((2**24-1)*2**105)
    for i,row in enumerate(raw_rows):
        a.due()
        need(type(row) is dict and set(row)=={"name","constant","coefficients","origin"},
             "Closed saved row")
        name=row["name"]
        need(type(name) is str and len(name)<=128 and name not in names,"Unique original row")
        names.add(name)
        c,g=a.parse(row["constant"]),a.vector(row["coefficients"])
        o=row["origin"]
        need(type(o) is dict,"Original row origin")
        if i<12:
            need(name=="a_nonnegative_"+str(i) and c==0 and
                 g==tuple(Fraction(int(j==i)) for j in range(DIM)) and
                 o=={"kind":"NONNEGATIVE_PRIMARY_TYPE","coordinate":i},"Nonnegative row identity")
        elif i==12:
            need(name=="original_parent_budget" and c==4-old_cost and
                 g==tuple(-x for x in cost) and
                 o=={"kind":"ORIGINAL_PARENT_L1_BUDGET","budget":4},"Original parent budget row")
        elif i<367:
            s=source_rows[i-13]
            need(type(s) is dict and set(s)=={"row_id","original_index","role","sign","required"},
                 "Original protected metadata")
            rid,index,role,sign=(s[k] for k in ("row_id","original_index","role","sign"))
            need(type(rid) is int and 0<=rid<2**64 and rid not in ids and
                 type(index) is int and 0<=index<384 and index not in indices and
                 type(sign) is int and sign in (-1,1) and
                 type(role) is str and 0<len(role)<=128,"Original unique protected roles")
            ids.add(rid);indices.add(index)
            need(name=="protected_"+str(rid) and o=={
                "kind":"ORIGINAL_PROTECTED_TRAIN_ROW","row_id":rid,"original_index":index,
                "role":role,"sign":sign},"Protected-row order/origin")
        else:
            j=i-367
            need(name=="finite_halfword_max_"+str(j) and c==maximum and
                 g==tuple(Fraction(-int(k==j)) for k in range(DIM)) and
                 o=={"kind":"FINITE_F32_HALFWORD_HULL","coordinate":j},"Finite word hull identity")
        rows.append((name,c,g))
    need({24220104,24220105}<=ids,"Original wrong-sign protected rows retained")
    return tuple(rows),anchor,cost,hessian,old_cost

def saved_witness(records, which, a):
    terminal_ordinal,summary_ordinal=(115,118) if which==0 else (213,216)
    p=record_at(records,terminal_ordinal,"PROPOSAL_EVENT")
    need(p.get("ordinal")==which+1 and p.get("representation")=="hcsn","Fixed proposal slot")
    t=p.get("event")
    need(type(t) is dict and t.get("phase")=="TERMINAL" and t.get("kind")==KINDS[which] and
         t.get("schema")=="hepta.primary12.active-set-event.v1" and
         t.get("status")=="KKT_CANDIDATE_REQUIRES_INDEPENDENT_CHECK",
         "Saved terminal witness, not a new proposal")
    need(t.get("actual_readout_checked") is False and
         t.get("physical_candidate_materialized") is False,"Saved continuous-only witness")
    point=a.vector(t.get("point"))
    raw_multipliers=t.get("multipliers")
    need(type(raw_multipliers) is dict and tuple(sorted(raw_multipliers))==SUPPORTS[which],
         "Exact fixed sparse original-row support")
    multipliers={name:a.parse(raw_multipliers[name]) for name in SUPPORTS[which]}
    need(all(x>=0 for x in multipliers.values()),"Nonnegative dual witnesses")
    q=record_at(records,summary_ordinal,"PROPOSAL_SUMMARY")
    need(q.get("ordinal")==which+1 and type(q.get("result")) is dict,"Original summary slot")
    saved=q["result"]
    need(saved.get("representation")=="hcsn" and saved.get("objective")==KINDS[which] and
         saved.get("status")=="CONTINUOUS_OPTIMUM_INDEPENDENTLY_VERIFIED" and
         saved.get("point")==t["point"],"Saved summary and terminal agree")
    check=saved.get("independent_KKT")
    need(type(check) is dict and check.get("schema")=="hepta.primary12.kkt-check.v1" and
         check.get("objective")==KINDS[which] and check.get("multipliers")==raw_multipliers and
         check.get("original_rows_checked")==379 and check.get("stationarity_coordinates")==12 and
         check.get("complementary_support_terms")==len(multipliers) and
         check.get("continuous_optimality_on_supplied_domain_verified") is True and
         check.get("optimizer_calls_in_this_checker")==0,"Original checked summary identity")
    for k in ("actual_readout_checked","provenance_authenticated","physical_F32_feasibility_claimed",
              "quality_or_NDU_improvement_claimed"):
        need(check.get(k) is False,"Producer KKT scope boundary")
    need(saved.get("physical_F32_feasibility_claimed") is False and
         saved.get("quality_or_NDU_improvement_claimed") is False,"No physical/quality promotion")
    value,dual=(a.parse(check[k]) for k in ("objective_value","dual_value"))
    if which==0:
        need(check.get("unique_optimum") is False and
             saved.get("objective_quantity")=="ORIGINAL_PARENT_POSTERIOR_WEIGHTED_L1",
             "L1 uniqueness not established")
        mapped=a.parse(saved["whole_field_parent_weighted_l1"])
    else:
        need(check.get("unique_optimum") is True and
             saved.get("objective_quantity")=="HALF_PHYSICAL_POSTERIOR_WEIGHTED_L2_SQUARED" and
             saved.get("whole_field_weighted_l2_squared") is None,
             "L2 units and unavailable fixed old24 squared term")
        mapped=a.parse(saved["physical_posterior_weighted_l2_squared"])
    return point,multipliers,value,dual,mapped

def audit_saved_hcsn(records, emit, due):
    """Owner validates raw chain/ZIP/source identities before this single call.
    Output rows are private. Errors preserve only completed record prefixes.
    """
    global _STARTED
    need(_STARTED is False,"Single saved-domain audit; no reentry")
    _STARTED=True
    a=Arithmetic(emit,due)
    failure=record_at(records,223,"FAILURE")
    need(failure.get("exception_type")=="ValueError" and
         failure.get("message")=="Durable journal cap; original prefix retained" and
         failure.get("earlier_completion_records_never_override_external_failure") is True,
         "Original final failure retained")
    rows,anchor,cost,hessian,old_cost=load_domain(records,a)
    by_name={name:(constant,normal) for name,constant,normal in rows}
    for name,constant,normal in rows:
        slack=a.add(constant,a.dot(normal,anchor))
        a.out("ANCHOR_SLACK",{"row":name,"slack":qwire(slack),"nonnegative":slack>=0})
        a.counts["anchor_rows"]+=1
        need(slack>=0,"Saved original anchor violates saved domain")
    output=[]
    for which in range(2):
        due()
        point,multipliers,stored_value,stored_dual,stored_mapped=saved_witness(records,which,a)
        slacks={}
        for name,constant,normal in rows:
            slack=a.add(constant,a.dot(normal,point));slacks[name]=slack
            a.out("POINT_SLACK",{"objective":KINDS[which],"row":name,
                "slack":qwire(slack),"nonnegative":slack>=0})
            a.counts["point_rows"]+=1
            need(slack>=0,"Saved point violates an original-domain row")
        for name,multiplier in multipliers.items():
            product=a.mul(multiplier,slacks[name])
            a.out("COMPLEMENTARITY",{"objective":KINDS[which],"row":name,
                "multiplier":qwire(multiplier),"slack":qwire(slacks[name]),
                "product":qwire(product),"zero":product==0})
            a.counts["complementarity"]+=1
            need(product==0,"Noncomplementary saved witness")
        gradient=cost if which==0 else tuple(a.mul(hessian[j],point[j]) for j in range(DIM))
        dual_gradient=[]
        for j in range(DIM):
            value=a.total(a.mul(multiplier,by_name[name][1][j])
                          for name,multiplier in multipliers.items())
            a.out("STATIONARITY",{"objective":KINDS[which],"coordinate":j,
                "primal_gradient":qwire(gradient[j]),"dual_gradient":qwire(value),
                "equal":gradient[j]==value})
            a.counts["stationarity"]+=1
            need(value==gradient[j],"Saved multiplier stationarity failed")
            dual_gradient.append(value)

        linear_dual=-a.total(a.mul(multiplier,by_name[name][0])
                             for name,multiplier in multipliers.items())
        if which==0:
            primal=a.dot(cost,point)
            dual=linear_dual
            mapped=a.add(old_cost,primal)
        else:
            primal=a.div(a.dot(point,gradient),Fraction(2))
            correction=a.div(a.total(a.div(a.mul(x,x),hessian[j])
                                    for j,x in enumerate(dual_gradient)),Fraction(2))
            dual=a.add(linear_dual,-correction)
            mapped=a.mul(Fraction(2),primal)
        equal=(primal==dual==stored_value==stored_dual and mapped==stored_mapped)
        a.out("PRIMAL_DUAL",{"objective":KINDS[which],"primal":qwire(primal),
            "dual":qwire(dual),"stored_objective":qwire(stored_value),
            "stored_dual":qwire(stored_dual),"mapped_physical_quantity":qwire(mapped),
            "stored_mapped_quantity":qwire(stored_mapped),"all_equal":equal})
        a.counts["objective_pairs"]+=1
        need(equal,"Exact objective/dual/units disagree")
        output.append({"objective":KINDS[which],"continuous_optimum_on_saved_domain_verified":True,
            "unique_continuous_optimum":True if which==1 else None,
            "L1_uniqueness_status":"NOT_ANALYZED" if which==0 else "NOT_APPLICABLE",
            "objective_value":qwire(primal),"mapped_quantity":qwire(mapped),
            "physical_F32_candidate_created":False,"actual_F64_readout_checked":False,
            "quality_or_NDU_improvement_claimed":False})
    need(a.counts["rational_inputs"]==5017 and a.counts["anchor_rows"]==379 and
         a.counts["point_rows"]==758 and a.counts["complementarity"]==23 and
         a.counts["stationarity"]==24 and a.counts["objective_pairs"]==2 and
         a.counts["mathematical_records"]==1186,"Complete fixed saved-only audit counts")
    return {"schema":"hepta.primary12-hcsn.saved-domain-kkt-result.v1",
        "status":"COMPLETED_SAVED_DOMAIN_AUDIT","original_execution_status":"failed",
        "original_failure_preserved":True,"EWMA_new_audit":"NOT_INCLUDED",
        "counts":dict(a.counts),"observed_Fraction_numerator_denominator_bit_peak":a.peak,
        "outcomes":output,"raw_input_to_domain_reconstruction_performed":False,
        "original_source_construction_review_required":True,
        "source_chain_identity_required_from_owner":True,
        "original_solver_calls":0,"original_checker_calls":0,"new_optimizers":0,
        "new_candidates":0,"F32_rounding":0,"RNG":0,"model":0,"forward":0,
        "native":0,"SDK":0,"production_adoption_admitted":False}
