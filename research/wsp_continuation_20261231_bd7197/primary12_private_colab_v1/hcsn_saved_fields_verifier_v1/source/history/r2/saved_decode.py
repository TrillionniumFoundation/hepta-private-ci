"""Saved-domain parser plus two fixed endpoints. No solver/domain construction."""
from fractions import Fraction
import ast
import hashlib
import io
import struct
import zipfile
import shared as S

need=S.need
DIM=12
ROWS=379
ORIGINAL_RUN="wsp-bd719729-primary12-private-colab-v1"
AUDIT_RUN="wsp-bd719729-primary12-hcsn-saved-kkt-local-once-v2"
KINDS=("MIN_ORIGINAL_POSTERIOR_L1","MIN_PARENT_POSTERIOR_WEIGHTED_L2")
PARENT_SHA="e003236f2fa032efb1db42c48a240243e7f4369ff77161ad1554c90fae6f87f5"
CURRENT_SHA="3dfc665db84401ec4be1fa951dea92995fb979526baad6a189a269b7d065b4ff"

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

def fixed_targets(records,a):
    points=[]
    for which,(ordinal,summary_ordinal) in enumerate(((115,118),(213,216))):
        p=record_at(records,ordinal,"PROPOSAL_EVENT")
        need(p.get("ordinal")==which+1 and p.get("representation")=="hcsn","FIXED_TARGET_SLOT")
        t=p.get("event")
        need(type(t) is dict and t.get("schema")=="hepta.primary12.active-set-event.v1" and
             t.get("phase")=="TERMINAL" and t.get("kind")==KINDS[which] and
             t.get("status")=="KKT_CANDIDATE_REQUIRES_INDEPENDENT_CHECK" and
             t.get("actual_readout_checked") is False and
             t.get("physical_candidate_materialized") is False,"FIXED_CONTINUOUS_TARGET")
        p2=record_at(records,summary_ordinal,"PROPOSAL_SUMMARY")
        need(p2.get("ordinal")==which+1 and type(p2.get("result")) is dict,"FIXED_SUMMARY_SLOT")
        q=p2["result"]
        need(q.get("representation")=="hcsn" and q.get("objective")==KINDS[which] and
             q.get("status")=="CONTINUOUS_OPTIMUM_INDEPENDENTLY_VERIFIED" and
             q.get("point")==t.get("point") and q.get("physical_F32_feasibility_claimed") is False and
             q.get("quality_or_NDU_improvement_claimed") is False,"UNCHANGED_FIXED_SAVED_POINT")
        if which==1:
            need(q.get("objective_quantity")=="HALF_PHYSICAL_POSTERIOR_WEIGHTED_L2_SQUARED",
                 "L2_HALF_PHYSICAL_UNITS")
        point=a.vector(t.get("point"));need(all(v>=0 for v in point),"NONNEGATIVE_TARGET")
        points.append(point)
    return tuple(points)

def saved_slacks(inputs,a):
    result=S.parse_json(inputs["audit_result"])
    public=S.parse_json(inputs["audit_public"])
    external=S.parse_json(inputs["audit_external"])
    need(result.get("schema")=="hepta.primary12-hcsn.saved-domain-kkt-result.v1" and
         result.get("execution_id")==AUDIT_RUN and result.get("status")=="COMPLETED_SAVED_DOMAIN_AUDIT" and
         result.get("original_execution_status")=="failed" and result.get("F32_rounding")==0 and
         result.get("new_candidates")==0,"COMPLETED_SAVED_AUDIT")
    need(result.get("bindings",{}).get("source_freeze")==S.descriptor(inputs["audit_source_freeze"]),
         "PINNED_AUDIT_SOURCE_CHAIN")
    need(public.get("execution_id")==AUDIT_RUN and public.get("completed") is True and
         public.get("audited_points")==2 and public.get("durable_mathematical_records")==1186,
         "SAVED_PUBLIC_AUDIT_SCOPE")
    need(external.get("schema")=="hepta.primary12-hcsn.root-actual-external-observation.v1" and
         external.get("execution_id")==AUDIT_RUN and external.get("tool_exit_code")==0 and
         external.get("external_terminal_observed") is True and
         external.get("saved_only_audit_completed") is True,"SAVED_REAL_EXTERNAL_SUCCESS")
    lines=inputs["audit_records"].splitlines(keepends=True)
    need(len(lines)==1186,"EXACT_1186_SAVED_RECORDS")
    previous="0"*64;tables={"ANCHOR":{},KINDS[0]:{},KINDS[1]:{}}
    counts={}
    for ordinal,line in enumerate(lines,1):
        a.due();need(line.endswith(b"\n") and len(line)<=16384,"SAVED_AUDIT_RECORD_BOUND")
        obj=S.parse_json(line)
        need(type(obj) is dict and set(obj)=={"event","execution_id","ordinal","payload",
             "previous_record_sha256","schema"} and
             obj["schema"]=="hepta.primary12-hcsn.saved-kkt-record.v1" and
             obj["execution_id"]==AUDIT_RUN and type(obj["ordinal"]) is int and
             obj["ordinal"]==ordinal and obj["previous_record_sha256"]==previous,"SAVED_AUDIT_CHAIN")
        previous=S.sha(line);event=obj["event"];counts[event]=counts.get(event,0)+1
        p=obj["payload"]
        if event in ("ANCHOR_SLACK","POINT_SLACK"):
            key="ANCHOR" if event=="ANCHOR_SLACK" else p.get("objective")
            need(key in tables and p.get("nonnegative") is True,"SAVED_FEASIBLE_SCOPE")
            name=p.get("row");wire=p.get("slack")
            need(type(name) is str and name not in tables[key] and type(wire) is dict and
                 set(wire)=={"numerator_hex","denominator_hex"} and
                 all(type(v) is str and len(v)<=2048 for v in wire.values()),"SAVED_SLACK_WIRE")
            tables[key][name]=wire
    need(counts=={"ANCHOR_SLACK":379,"POINT_SLACK":758,"COMPLEMENTARITY":23,
                  "STATIONARITY":24,"PRIMAL_DUAL":2},"SAVED_AUDIT_EVENT_COUNTS")
    need(previous==result["private_record_journal"]["last_durable_chain"] and
         all(len(v)==379 for v in tables.values()),"SAVED_AUDIT_FINAL_CHAIN")
    a.mark("saved_audit_chain_records",1186)
    return tables

def selected_zip_member(raw,name,expected_members,expanded_cap,a):
    a.due();need(type(raw) is bytes and len(raw)<=2*S.MIB,"SELECTED_ZIP_CAP")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        info=z.infolist();need(len(info)==expected_members,"SELECTED_ZIP_MEMBER_COUNT")
        seen=set();total=0
        for i in info:
            S.relative(i.filename)
            need(i.filename not in seen and not i.is_dir() and not i.flag_bits&1,"UNIQUE_REGULAR_MEMBER")
            seen.add(i.filename);need(0<=i.file_size<=2*S.MIB,"ZIP_MEMBER_SIZE")
            total+=i.file_size
        need(total<=expanded_cap and name in seen,"SELECTED_ZIP_EXPANDED_CAP")
        out=z.read(name)
        need(len(out)==z.getinfo(name).file_size,"SELECTED_MEMBER_COMPLETE_CRC")
    a.mark("selected_member_CRC_reads_completed");return out

def npy_payload(raw,a):
    need(type(raw) is bytes and len(raw)<=2048 and raw[:6]==b"\x93NUMPY","STRICT_NPY")
    if raw[6:8]==b"\x01\x00":offset=10;size=int.from_bytes(raw[8:10],"little")
    elif raw[6:8]==b"\x02\x00":offset=12;size=int.from_bytes(raw[8:12],"little")
    else:raise ValueError("NPY_VERSION")
    need(0<size<=1024 and offset+size+384==len(raw),"NPY_FIXED_LENGTH")
    header=raw[offset:offset+size]
    need(header.endswith(b"\n"),"NPY_HEADER_NEWLINE")
    obj=ast.literal_eval(header.decode("ascii"))
    need(type(obj) is dict and set(obj)=={"descr","fortran_order","shape"} and
         obj["descr"]=="<f4" and obj["fortran_order"] is False and obj["shape"]==(2,48),
         "NPY_F32_SHAPE_ORDER")
    a.mark("NPY_header_literal_parses_completed");return raw[offset+size:]

def physical_fields(outer,a):
    inner=selected_zip_member(outer,"normal_outputs/PRIMARY12_COMPLETE.private.zip",29,6*S.MIB,a)
    need(S.descriptor(inner)=={"bytes":1158040,"sha256":"b8fec41052bb0912e865ea48bf764624f435158ae336734f48ce0c7f149cb855"},"PINNED_INNER")
    stage=selected_zip_member(inner,"inputs/ORIGINAL_STAGE_A.private.zip",20,4*S.MIB,a)
    need(S.descriptor(stage)=={"bytes":748086,"sha256":"6c747e1ead028d99149c8f07c973f98a334c51864f9c63efcbbf62f9bc74935e"},"PINNED_STAGE_A")
    fields=selected_zip_member(stage,"inputs/HCSN_FIELDS.npz",30,4*S.MIB,a)
    need(S.descriptor(fields)=={"bytes":1314,"sha256":"2a688d9d69d057ec253fb463a53f78b13e4acbc901ac25621c754c309b2797ee"},"PINNED_FIELD_NPZ")
    values=[]
    for name,expected in (("hcsn_joint_candidate.npy",CURRENT_SHA),("hcsn_prior.npy",PARENT_SHA)):
        raw=selected_zip_member(fields,name,2,4096,a);payload=npy_payload(raw,a)
        need(S.sha(payload)==expected,"PINNED_PHYSICAL_PAYLOAD");values.append(payload)
    return tuple(values)

def decode_inputs(inputs,records,a):
    failure=record_at(records,223,"FAILURE")
    need(failure.get("exception_type")=="ValueError" and
         failure.get("message")=="Durable journal cap; original prefix retained" and
         failure.get("earlier_completion_records_never_override_external_failure") is True,
         "ORIGINAL_FAILURE_RETAINED")
    rows,anchor,cost,hessian,old_cost=load_domain(records,a)
    targets=fixed_targets(records,a);slacks=saved_slacks(inputs,a)
    current,parent=physical_fields(inputs["original_archive"],a)
    original=record_at(records,53,"HCSN_DOMAIN")
    need(a.counts.get("rational_input_completed")==4988,"FIXED_INPUT_PARSE_COUNT")
    names={row[0] for row in rows}
    need(all(set(t)==names for t in slacks.values()),"ALL379_SAVED_SLACK_NAMES")
    return {"rows":rows,"anchor":anchor,"cost":cost,"hessian":hessian,"old_cost":old_cost,
            "targets":targets,"saved_slacks":slacks,"current":current,"parent":parent,
            "old48_words":tuple(original["domain"]["original_old24_words"]),
            "source_rows":original["source_rows"]}
