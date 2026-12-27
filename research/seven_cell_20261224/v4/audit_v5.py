"""Reverse the projected metadata without touching samples, programs or prior GO bytes."""
from copy import deepcopy
from pathlib import Path
import sys

from prefix_oracle import check
from v5_recipe import PARENT, SOURCE, FAILED, UNITS, STUDY, EXPOSURE, verified, pin, encode, project, inventory


def check_plan(prior,observation,area,out,socket,data):
    orig,old,hist=[verified(prior/k,d) for k,d in PARENT.items()]
    c,m,h=[deepcopy(data[k]) for k in ("DRAFT.json","ASSETS.json","HISTORY.json")]
    check(c["unit_order"]==UNITS and c["study_id"]==STUDY and c["source_manifest"]==
          dict(path=str(area/"src/SOURCE_MANIFEST_B2_V5.json"),bytes=21783,sha256=SOURCE),
          "exact frozen source")
    check(c["source_root"]==str(area/"src") and c["output_directory"]==str(out) and
          c["transport_root"]==str(socket) and c["curator_catalog_request"]==
          dict(go=None,maximum_active_ns=60_000_000_000,
               output=str(out/"shared/curator-catalog/CURATOR_CATALOG.json")),"fresh destinations")
    for k,f in (("accounting_contract","ACCOUNTING_B2.json"),("storage_contract","STORAGE_B2.json")):
        check(c[k]==dict(orig[k],path=str(area/"src"/"protocol"/f)),"same contract bytes")
    for k,item,name in (("frozen_asset_manifest",m,"ASSETS.json"),("historical_cost_inventory",h,"HISTORY.json")):
        check(c[k]==pin(area/name,encode(item)),"projected documents")
    expected=pin(observation,observation.read_bytes())
    check(expected["sha256"]==FAILED and h.pop("previous_V4_inventory")==orig["historical_cost_inventory"]
          and h.pop("V5_disclosure")==EXPOSURE,"history pointer")
    for k in ("original_scope_reports","known_failed_studies"):
        check(h[k].pop()==expected,"failed V4 kept")
    for k in ("status","scope"):
        h[k]=hist[k]
    check(h==hist,"reverse history")
    check(m["decision_basis"].pop("V5_revision")==EXPOSURE and
          m["decision_basis"]["A2_qualification"]==c["a2_qualification"] and
          m["source_manifest"]==c["source_manifest"],"metadata binding")
    m["decision_basis"]["A2_qualification"]=orig["a2_qualification"]
    m["source_manifest"]=orig["source_manifest"]
    for row,prev in zip(m["materializations"],old["materializations"],strict=True):
        role=prev["role"]
        before=prev["destination"]
        after=dict(before,path=str(out/"assets"/Path(before["path"]).name))
        cls,sep,name=role.partition(".")
        table=c if not sep else c[{"library":"libraries","encoding":"encoding_files"}[cls]]
        field=name if sep else role
        check(table[field]==m["role_pins"][role]==row["destination"]==after,"aligned role")
        row["destination"]=before
        m["role_pins"][role]=before
        table[field]=before
    check(encode(m)==encode(old),"all metadata other than destinations and declaration")
    for k in ("frozen_asset_manifest","historical_cost_inventory","source_manifest","source_root",
              "storage_contract","accounting_contract","study_id","output_directory","transport_root",
              "curator_catalog_request"):
        c[k]=orig[k]
    check(encode(c)==encode(orig),"all other original fields")
    return inventory(data,area)


def changed(data,fn):
    trial=deepcopy(data)
    fn(trial)
    return trial


def run(prior,obs,area,out,socket):
    args=prior,obs,area,out,socket
    data=project(*args)
    summary=check_plan(*args,data)
    examples=[
        lambda d:d["DRAFT.json"]["unit_order"].reverse(),
        lambda d:d["DRAFT.json"]["learning_generations"].append(3),
        lambda d:d["DRAFT.json"].update(owner_expires_ms=1798338598969),
        lambda d:d["DRAFT.json"]["curator_catalog_request"].update(go={}),
        lambda d:d["DRAFT.json"]["a2_binary"].update(bytes=0),
        lambda d:d["DRAFT.json"]["encoding_files"]["normalizer"].update(bytes=0),
        lambda d:d["DRAFT.json"]["source_manifest"].update(sha256="0"*64),
        lambda d:d["ASSETS.json"]["materializations"][4]["origin"].update(bytes=1),
        lambda d:d["ASSETS.json"]["deferred_data_outputs"].clear(),
        lambda d:d["HISTORY.json"]["original_scope_reports"].pop(),
        lambda d:d["HISTORY.json"].update(historical_total_active_ns=0)]
    for fn in examples:
        trial=changed(data,fn)
        # Keep document pins internally consistent to test field comparisons, not only SHA.
        for field,name in (("frozen_asset_manifest","ASSETS.json"),("historical_cost_inventory","HISTORY.json")):
            trial["DRAFT.json"][field]=pin(area/name,encode(trial[name]))
        try:
            check_plan(*args,trial)
        except ValueError:
            continue
        raise AssertionError("mutated inputs accepted")
    return dict(freeze=summary,reverse_fields_equal=True,non_payload_negative_cases=len(examples))


if __name__=="__main__":
    print(encode(run(*map(Path,sys.argv[1:]))).decode(),end="")
