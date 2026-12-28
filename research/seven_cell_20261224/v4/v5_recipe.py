"""Pure projections for one prospective study. No GO creation, role or study execution."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys

from prefix_oracle import check
from stage_v5 import HERE, MANIFEST, PYSET

PARENT = {
    "EXECUTION_INPUTS_B2_V4.json": "ddd6bfbc36e32c987df8569113fb686c5cdfd85be6234448c1d1fc52b6d88abb",
    "FROZEN_ASSETS_B2_V4.json": "7bfd4efa1e1165356f62fa5c4192d18dde414213ec33748590af89719a1a29d5",
    "HISTORICAL_COST_INVENTORY_B2_V4.json": "dc70cc35db21849f16f96f119b077c58ed89de5186062166ca268140baa9a4ec",
}
FAILED = "c59a687e0143e36a424be8bc7f07baeace9f6a2c02e85baf481ed20aa39ed946"
SOURCE = "6fe78e5c8d7a18bbec484e3e4a8a3a0a4965a2316533aea68464266bd567bacd"
ARMS = ("frozen","hia_local","reverse_mode","box_lsq","two_sided","last_row","shuffled_credit")
UNITS = [f"{arm}:{s}" for arm in ARMS for s in range(20261223101,20261223109)]
STUDY = "seven-cell-har-b2-v5-083a"
EXPOSURE = dict(previous_V4_stopped=True,previous_V4_learner_E_released=False,
                prior_curator_label_identity_roles=["V1","V2","E"],
                earlier_training_and_validation_failures_known=True,
                fresh_independent_subject_sample=False,
                feature_provenance_field_repair=True,
                incremental_cost_and_complete_directory_rescan=True,
                separate_scanner_check_required=True,formal_protocol_changed=False,
                V4_aggregate_storage_flag_only_describes_B1_to_B2=True)


def encode(data):
    return (json.dumps(data,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()


def pin(path,raw):
    check(path.is_absolute() and ".." not in path.parts,"absolute planned pin")
    return dict(path=str(path),bytes=len(raw),sha256=sha256(raw).hexdigest())


def verified(path,digest):
    raw=path.read_bytes()
    check(sha256(raw).hexdigest()==digest,"input drift "+path.name)
    return json.loads(raw)


def replace_role(c,role,item):
    if role.startswith("library."):
        c["libraries"][role.split(".")[1]]=item
    elif role.startswith("encoding."):
        c["encoding_files"][role.split(".")[1]]=item
    else:
        check(role in c and role.startswith("a2_"),"specific materialized role")
        c[role]=item


def project(prior,observation,area,output,transport):
    check(all(p.is_absolute() and ".." not in p.parts
              for p in (area,output,transport)),"absolute private destinations")
    roots={area,output,transport}
    check(len(roots)==3 and all(a not in b.parents for a in roots for b in roots),
          "disjoint destinations")
    check(len(str(transport/"a2.a6.s7.g2.nu.sn.999"))<=72,"short transport")
    old,m,h=[verified(prior/k,d) for k,d in PARENT.items()]
    v=verified(observation,FAILED)
    check(v["external_h_original"]["exit_code"]==1 and
          v["generation_closures"]==88 and v["phase_COST_count"]==8052 and
          not v["E_RELEASE_EVENT_file_present"] and not v["E_RELEASE_file_present"]
          and v["original_controller_status"]=="RETURNED_INCOMPLETE" and
          v["E_slot_events"]==0 and v["outcomes"]==dict(FAILED_NO_CANDIDATE=17,NO_UPDATE=16,REJECT=55),
          "unaltered failed denominator")
    direct=area/"src"
    manifest=verified(HERE/"v5_source.json",SOURCE)
    check(manifest["scientific_protocol_sha256"]==old["protocol_sha256"]
          and manifest["python_set_sha256"]==PYSET and manifest["parent_manifest"]["sha256"]
          ==old["source_manifest"]["sha256"],"science lineage")
    check(old["unit_order"]==UNITS and old["learning_generations"]==[1,2]
          and old["owner_valid_from_ms"]==1798079398968 and old["owner_expires_ms"]==1798338598968,
          "frozen units and lease")
    c=deepcopy(old)
    c.update(source_root=str(direct),source_manifest=pin(direct/MANIFEST,(HERE/"v5_source.json").read_bytes()),
             study_id=STUDY,output_directory=str(output),transport_root=str(transport))
    check(output!=Path(old["output_directory"]) and transport!=Path(old["transport_root"])
          and direct!=Path(old["source_root"]),"fresh roots")
    c["curator_catalog_request"].update(go=None,output=str(output/"shared/curator-catalog/CURATOR_CATALOG.json"))
    for k in ("accounting_contract","storage_contract"):
        c[k]["path"]=str(direct/"protocol"/Path(c[k]["path"]).name)
    history_pin=pin(observation,observation.read_bytes())
    h.update(previous_V4_inventory=old["historical_cost_inventory"],V5_disclosure=EXPOSURE,
             status="HISTORY_INCOMPLETE_BEFORE_NEW_V5_STUDY",
             scope="B1 prospective accounting only. Earlier failures and unknowns are not zero. "
                   "V5 software, review, preparation and measurements before dispatch are engineering history.")
    for k in ("known_failed_studies","original_scope_reports"):
        h[k].append(history_pin)
    check(len(h["original_scope_reports"])==8 and h["historical_total_active_ns"] is None and
          not h["history_inventory_exhaustive"] and not h["raw_to_result_complete"],"history")
    m["source_manifest"]=c["source_manifest"]
    m["decision_basis"]["V5_revision"]=EXPOSURE
    copies=m["materializations"]
    check(len(copies)==len({r["role"] for r in copies})==12 and
          len(m["role_pins"])==16,"complete roles")
    for r in copies:
        role=r["role"]
        dest=r["destination"]
        check(dest==m["role_pins"][role] and Path(dest["path"]).parent==Path(old["output_directory"])/"assets"
              and dest["bytes"]==r["origin"]["bytes"] and dest["sha256"]==r["origin"]["sha256"],
              "same original asset bytes")
        dest["path"]=str(output/"assets"/Path(dest["path"]).name)
        replace_role(c,role,dest)
        m["role_pins"][role]=dest
    check(len({r["destination"]["path"] for r in copies})==12 and
          sum(r["origin"]["bytes"] for r in copies)==73742541,"all materializations")
    m["decision_basis"]["A2_qualification"]=c["a2_qualification"]
    c["historical_cost_inventory"]=pin(area/"HISTORY.json",encode(h))
    c["frozen_asset_manifest"]=pin(area/"ASSETS.json",encode(m))
    return {"HISTORY.json":h,"ASSETS.json":m,"DRAFT.json":c}


def bind(draft,pin_go,curator):
    check(draft["curator_catalog_request"]["go"] is None and
          curator["schema"]=="hepta.learn.har.a4-curator-catalog.go.v1" and
          curator["role"]=="independent_curator" and curator["status"]=="GO" and
          curator["label_identity_export_authorized"] is True and
          curator["output"]==draft["curator_catalog_request"]["output"] and
          curator["source_manifest_sha256"]==draft["source_manifest"]["sha256"]==SOURCE and
          curator["curator_result_sha256"]==draft["curator_result"]["sha256"] and
          curator["maximum_active_ns"]==draft["curator_catalog_request"]["maximum_active_ns"]==
          60_000_000_000 and curator["model_calls"]==curator["training_updates"]==0 and
          pin_go==pin(Path(pin_go["path"]),encode(curator)),"separate scoped curator record")
    c=deepcopy(draft)
    c["curator_catalog_request"]["go"]=pin_go
    reverse=deepcopy(c)
    reverse["curator_catalog_request"]["go"]=None
    check(encode(reverse)==encode(draft),"only one field")
    return c


def inventory(data,area):
    return {k: {s:v for s,v in pin(area/k,encode(z)).items() if s!="path"} for k,z in data.items()}


if __name__=="__main__":
    prior,obs,area,out,transport=map(Path,sys.argv[1:])
    print(encode(inventory(project(prior,obs,area,out,transport),area)).decode(),end="")
