"""Fixed admission/ownership/quota negatives; no new kernel evaluations."""
from dataclasses import replace
from types import SimpleNamespace
from config import THETA,C0
from contracts import admit,AdmissionError,ResourceError
from ledger_store import Ledger,Store
from grid_adjoint import reverse
def refusal_cases(store,ledger,trace):
    theta=list(THETA)
    def changed(index,value):
        x=theta[:];x[index]=value;return x
    def reverse_bad(owner,omission=None,tr=trace):
        return reverse(tr,owner,ledger,store,"unexpected_refusal_work",omission)
    limited=Ledger(store,{"math_calls":0})
    raw=SimpleNamespace(bytes=0,raw_limit=0)
    cases=[
      ("length",lambda:admit(theta[:-1],C0,32,"ndu"),AdmissionError),
      ("bool_parameter",lambda:admit(changed(0,True),C0,32,"ndu"),AdmissionError),
      ("nan_parameter",lambda:admit(changed(0,float("nan")),C0,32,"ndu"),AdmissionError),
      ("inf_parameter",lambda:admit(changed(0,float("inf")),C0,32,"ndu"),AdmissionError),
      ("parameter_box",lambda:admit(changed(0,2.1),C0,32,"ndu"),AdmissionError),
      ("parameter_string",lambda:admit(changed(0,"0"),C0,32,"ndu"),AdmissionError),
      ("nan_context",lambda:admit(theta,float("nan"),32,"ndu"),AdmissionError),
      ("context_box",lambda:admit(theta,2.1,32,"ndu"),AdmissionError),
      ("bool_context",lambda:admit(theta,True,32,"ndu"),AdmissionError),
      ("small_grid",lambda:admit(theta,C0,8,"ndu"),AdmissionError),
      ("other_grid",lambda:admit(theta,C0,24,"ndu"),AdmissionError),
      ("bool_grid",lambda:admit(theta,C0,True,"ndu"),AdmissionError),
      ("kind",lambda:admit(theta,C0,32,"other"),AdmissionError),
      ("owner",lambda:reverse_bad(object()),AdmissionError),
      ("shape",lambda:reverse_bad(trace.owner,tr=replace(trace,weights=trace.weights[:-1])),
       AdmissionError),
      ("omission",lambda:reverse_bad(trace.owner,"unknown"),AdmissionError),
      ("work_quota",lambda:limited.add("math_calls"),ResourceError),
      ("raw_quota",lambda:Store.reserve(raw,1),ResourceError)]
    rows=[]
    for label,fn,wanted in cases:
        before=ledger.snapshot()
        try:
            returned=fn()
            row={"label":label,"exception":None,"returned_type":type(returned).__name__}
        except Exception as exc:
            row={"label":label,"exception":type(exc).__name__,"message":str(exc)}
        row["expected_exception"]=wanted.__name__
        row["before"]=before;row["after"]=ledger.snapshot()
        if label=="work_quota":row["isolated_guard"]=limited.snapshot()
        store.json("refusals/"+label+".json",row);rows.append(row)
        if row["exception"]!=wanted.__name__:raise AssertionError("wrong refusal: "+label)
        if row["before"]!=row["after"]:raise AssertionError("refusal entered kernel: "+label)
    return rows
