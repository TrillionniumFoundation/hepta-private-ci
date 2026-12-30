"""Arithmetic, ancestry and rollback audit, no third-party modules or data."""
from pathlib import Path
import json
from hashlib import sha256

HERE=Path(__file__).resolve().parent


def need(x,key):
    if not x:
        raise ValueError(key)


def verify(d=None):
    if d is None:
        d=json.loads((HERE/"sparse_results.json").read_bytes())
    need(d["freeze"]==sha256((HERE/"SPARSE_FROZEN.sha256").read_bytes()).hexdigest(),"lock")
    prior=json.loads((HERE/"alias_results.json").read_bytes())["training"][-1]["exchange"]["full_sha256"]
    need(d["physical_parent"]==prior and d["empty"]!=prior,"base")
    need(d["actual_device_actions"]==d["external_writes"]==0,"authority")
    seq=d["editions"]
    keep=d["empty"]
    charged=produced=hia=0
    for idx,(key,n,edges) in enumerate([("wordnet",142,60),("county",256,606)]):
        r=d["experiments"][key]
        a=r["adaptive"]
        need(a["degrees"]==n and a["edges"]==edges and a["upper_bound"]==n+edges and
             a["scalar_readings"]==sum(a["order_histogram"].values())==n+edges-a["forced_edges"],"cost")
        need(r["office"]["checked"]==r["office"]["produced"]==6*n,"Calc")
        charged+=a["scalar_readings"]
        produced+=r["office"]["produced"]
        hia+=a["hia_calls"]
        p=r["physical"]
        need(p==r["symbolic"] and p["positive"]==p["positive_correct"] and
             p["correct"]==p["queries"]==p["two_hop_sets"]==n and p["payments"]==p["exact_payments"]==15*n
             and p["missed"]==p["extra"]==0,"transcription")
        item=seq[idx]
        u=item["update"]
        need(item["scope"]==key and u["restored"]==keep and u["changed_f32"]==2*edges and
             u["bytes_changed"]==8*edges,"update")
        keep=u["full_sha256"]
    w=d["withdrawal"]
    need(w["affected"]==[2,0] and w["drop"]["changed_f32"]==w["reinstate"]["changed_f32"]==2
         and w["drop"]["restored"]==w["reinstate"]["full_sha256"]==keep
         and w["drop"]["full_sha256"]==w["reinstate"]["restored"]!=keep,"drop")
    need(w["revoke_second"]["restored"]==keep and
         w["revoke_second"]["full_sha256"]==w["revoke_first"]["restored"]==seq[0]["update"]["full_sha256"]
         and w["revoke_first"]["full_sha256"]==d["empty"],"revoke")
    runs=[seq[0]["replay"],seq[1]["replay"],w["check"],w["empty_replay"]]
    need(len({r["action"]["output_sha256"] for r in runs})==1,"ACT change")
    for r,totals in zip(runs,[(120,0),(120,1212),(118,1212),(0,0)],strict=True):
        need(r["checks_per_graph"]==65536 and r["old_lexical"]["decisions"]==65536 and
             r["old_lexical"]["full_layers"]==24 and r["old_lexical"]["mismatch"]==0 and
             r["action"]["physical_events"]==129 and r["action"]["mismatch"]==0,"regression")
        for k,v in zip(["wordnet","county"],totals,strict=True):
            info=r["groups"][k]
            need(info["on"]==v and info["margin"]>.48 and 0<=info["max_error"]<.02 and
                 0<=info["other_scope_abs"]<1e-6,"numeric")
    need(runs[0]["groups"]["wordnet"]["readout_sha256"]==runs[1]["groups"]["wordnet"]["readout_sha256"] and
         runs[1]["groups"]["county"]["readout_sha256"]==runs[2]["groups"]["county"]["readout_sha256"],
         "cross-scope change")
    return dict(full_layer_events=4*(256*3+129),lexical_and_graph_decisions=4*65536*3,
                computed=produced,readings=charged,hia=hia)


if __name__=="__main__":
    print(verify())
