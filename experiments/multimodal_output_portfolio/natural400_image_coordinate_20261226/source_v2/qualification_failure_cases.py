"""Fixed injected callback failures; no real file mutation or model execution."""
from contextlib import redirect_stderr
from fractions import Fraction as Q
from io import StringIO
import image_coordinate_exact_gate as gate
from qualification_support import (RetainerInjected, DeadlineInjected,
    SecondaryRetentionInjected, GateFinalRetentionInjected, dyadic_prefixes,
    aggregates, verify_divisions, vector)

def run_failure_cases(rec):
    rows=[]
    def retain_then_refuse(value):
        rec.prefix(value)
        raise RetainerInjected("fixed-retainer-after-complete-prefix")
    record,error,_=rec.invoke("F01_complete_prefix_unacknowledged","direct_exp",
        {"x":Q(1,3),"injection":"retainer_after_68_divisions"},
        lambda:gate.exp_enclosure(Q(1,3),check=rec.check,retain=retain_then_refuse))
    p=dyadic_prefixes(rec.case_prefixes(record))
    rows.append(rec.verify(record,error,expected_error=RetainerInjected,checks={
        "complete_actual_math_before_refusal":len(p)==1 and p[0]["answer"] is not None,
        "68_divisions_retained":len(p)==1 and len(p[0]["divisions"])==68 and verify_divisions(p[0]),
        "not_a_returned_enclosure":record["returned"] is False and record["answer"] is None}))

    for double in (False,True):
        name="F03_primary_survives_secondary_retainer" if double else "F02_deadline_partial_prefix"
        calls=[0]
        def checking():
            rec.check()
            calls[0]+=1
            if calls[0]==7:
                raise DeadlineInjected("fixed-check-after-five-divisions")
        def retaining(value):
            rec.prefix(value)
            if double:
                raise SecondaryRetentionInjected("fixed-secondary-retainer")
        stream=StringIO()
        def run():
            with redirect_stderr(stream):
                return gate.exp_enclosure(Q(1,3),check=checking,retain=retaining)
        record,error,_=rec.invoke(name,"direct_exp",
            {"x":Q(1,3),"check_refusal":7,"secondary_retainer":double},run,
            extra=lambda:{"check_calls":calls[0],"secondary_stderr":stream.getvalue()})
        p=dyadic_prefixes(rec.case_prefixes(record))
        checks={"five_completed_divisions":len(p)==1 and len(p[0]["divisions"])==5,
                "one_complete_series_stage":len(p)==1 and len(p[0]["stages"])==1,
                "partial_integer_identities":len(p)==1 and verify_divisions(p[0]),
                "original_deadline_retained":len(p)==1 and p[0]["primary_error"]["type"]=="DeadlineInjected",
                "check_stopped_at_seven":calls[0]==7,
                "no_answer":record["answer"] is None,
                "secondary_scope":("SecondaryRetentionInjected" in stream.getvalue()) if double
                                  else stream.getvalue()==""}
        rows.append(rec.verify(record,error,expected_error=DeadlineInjected,checks=checks))

    request={"old":vector(Q(0)),"new":vector(Q(1,4)),
             "historical":vector(Q(1,8)),"baseline":Q(1,16),"delta":Q(1,32)}
    def fail_final(value):
        rec.prefix(value)
        if value.get("operation")=="complete_or_partial_real_CE_gate":
            raise GateFinalRetentionInjected("fixed-final-gate-acknowledgement")
    record,error,_=rec.invoke("F04_final_gate_not_acknowledged","gate",request,
        lambda:gate.certify_actual_net_rewards(request["old"],request["new"],
          request["historical"],request["baseline"],request["delta"],
          check=rec.check,retain=fail_final))
    p=rec.case_prefixes(record); dy=dyadic_prefixes(p); ag=aggregates(p)
    checks={"all26_actual_enclosures_retained":len(dy)==26,
            "all_integer_identities":all(verify_divisions(v) for v in dy),
            "computed_but_not_acknowledged":len(ag)==1 and ag[0]["result"]["certified"] is True,
            "actual_divisions_preserved":sum(len(v["divisions"]) for v in dy)==1802,
            "no_return_or_adoption":record["returned"] is False and record["answer"] is None}
    rows.append(rec.verify(record,error,expected_error=GateFinalRetentionInjected,checks=checks))
    return rows
