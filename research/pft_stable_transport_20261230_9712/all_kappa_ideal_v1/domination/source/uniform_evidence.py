"""Link the existing ideal-family proof, finite candidate, and strict exact norm."""
from fractions import Fraction as F
import numpy as np
import uniform_io as io
import uniform_exact as exact

FIELDS={"base_w1","base_b1","a1","b1","base_w3","base_b3","a3","b3","base_ln_weight","base_ln_bias"}
ARTIFACTS={"input","analytic","coefficients","input_manifest","analytic_manifest",
           "candidate_manifest","global_public","global_witness","strict_public","strict_witness"}


def bind(request,documents,bundles,trace):
    refs=request["artifacts"]
    im,am,cm,gp,gw,sp,sw=(documents[k] for k in ("input_manifest","analytic_manifest",
        "candidate_manifest","global_public","global_witness","strict_public","strict_witness"))
    original,global_source,strict_source=(bundles[k] for k in ("original","global","strict"))
    gf,sf=global_source["manifest"],strict_source["manifest"]
    old,new=sf["original_artifacts"],sf["new_artifacts"]
    if (gf["qualification"]["passed"] is not True or sf["qualification"]["passed"] is not True
            or gf["parent"]!=old or gp["parent_artifact_sha256"]!=old
            or sp["original_artifact_sha256"]!=old or sp["new_artifact_sha256"]!=new):
        raise ValueError("complete inherited provenance tables differ")
    for table in (old,new):
        for value in table.values(): io.digest(value)
    if (set(old)!={"input","input_manifest","protocol","source_manifest","seal","candidate","analytic","result","candidate_manifest"}
            or set(new)!={"candidate","coefficients","dense_packet","freeze","manifest","operator","rank2_packet","result","seal","solver_witness"}):
        raise ValueError("inherited artifact roster differs")
    for key,role in (("input","input"),("input_manifest","input_manifest"),
                     ("analytic","analytic"),("candidate_manifest","analytic_manifest")):
        if old[key]!=refs[role]["sha256"]: raise ValueError("original artifact reference differs")
    for key,role in (("coefficients","coefficients"),("manifest","candidate_manifest"),
                     ("result","global_public"),("solver_witness","global_witness")):
        if new[key]!=refs[role]["sha256"]: raise ValueError("global artifact reference differs")
    if (old["source_manifest"]!=original["sha256"]
            or old["protocol"]!=original["hashes"]["JOINT_SCALE_PROTOCOL.json"]
            or old["input_manifest"]!=original["hashes"]["GELU_INPUT_MANIFEST.json"]
            or new["freeze"]!=global_source["sha256"]):
        raise ValueError("source freeze/protocol lineage differs")
    protocol=io.decode_json(original["sources"]["JOINT_SCALE_PROTOCOL.json"])
    if (im["schema"]!="hepta.laya_gelu.input_binding.v1" or protocol["input_sha256"]!=old["input"]
            or am["schema"]!="hepta.joint_scale.candidate_manifest.v1"
            or am["input_sha256"]!=old["input"] or am["source_manifest_sha256"]!=old["source_manifest"]
            or am["protocol_sha256"]!=old["protocol"]):
        raise ValueError("original array/protocol metadata mismatch")
    io.link_file(im["private_artifact"],refs["input"],"filename")
    io.link_file(am["analytic"],refs["analytic"])
    if (cm["schema"]!="hepta.rank2-piecewise.candidate-manifest.v1"
            or cm["freeze_sha256"]!=global_source["sha256"]
            or cm["candidate"]["sha256"]!=new["candidate"]
            or cm["head_rule"]!="F32(base_head + F64((F64(1/u)-1)*original_physical_w))"):
        raise ValueError("finite stored pipeline manifest mismatch")
    io.link_file(cm["coefficient_archive"],refs["coefficients"])
    io.link_file(cm["solver_witness"],refs["global_witness"])
    packet_hashes={r["name"]:r["sha256"] for r in cm["packet_files"]}
    if packet_hashes!={"RANK2_PACKET.private.bin":new["rank2_packet"],"DENSE_PACKET.private.bin":new["dense_packet"]}:
        raise ValueError("inherited packet identities differ")
    if (set(cm["original_fields"])!=FIELDS or set(cm["final_fields"])!=FIELDS
            or set(cm["candidate_arrays"])!=FIELDS|{"selected_rows","targets","left","right","u"}
            or set(cm["coefficient_arrays"])!={"a0","a1","v","w","q0","q1"}
            or cm["final_fields"]!={k:cm["candidate_arrays"][k] for k in FIELDS}):
        raise ValueError("complete field/archive metadata roster mismatch")
    for table in (cm["original_fields"],cm["final_fields"],cm["candidate_arrays"],cm["coefficient_arrays"]):
        for record in table.values(): io.check_record(record)
    if any(record["dtype"]!="float32" for table in (cm["original_fields"],cm["final_fields"]) for record in table.values()):
        raise ValueError("all ten inherited parameter fields must be stored F32")
    if io.sha(io.canonical(cm["original_fields"]))!=cm["parent_id"]:
        raise ValueError("original complete ten-field parent mismatch")
    if any(cm["original_fields"][k]!=cm["final_fields"][k] for k in FIELDS-{"base_w1","base_w3"}):
        raise ValueError("other eight field identities changed")
    if (gp["schema"]!="hepta.rank2-piecewise.construction.v1"
            or gp["status"]!="constructed_and_receivers_verified"
            or gp["freeze_sha256"]!=global_source["sha256"] or gp["bound_bytes_unchanged"] is not True):
        raise ValueError("upstream finite candidate did not complete")
    for key,count in (("coefficient_extractions",1),("global_optimizations",1),("new_candidates",1)):
        for suffix in ("attempted","completed"):
            value=gp[key+"_"+suffix]
            if type(value) is not int or value!=count: raise ValueError("upstream execution count mismatch")
    decodes=gp["packet_decode_ledger"]
    if (len(decodes)!=3 or [(x["packet"],x["mode"]) for x in decodes]!=[("rank2","vector"),("rank2","scalar"),("dense","vector")]
            or any(x[k] is not True for x in decodes for k in ("attempted","completed","all_fields_equal"))):
        raise ValueError("inherited three receiver validations incomplete")
    if (sp["schema"]!="hepta.rank2-optimized-strict.result.v1" or sp["status"]!="evaluated"
            or sp["freeze_sha256"]!=strict_source["sha256"]
            or any(sp[k] is not True for k in ("bound_bytes_unchanged","unchanged_other_eight_fields",
                "all_six_probability_admissions","all_six_strict_argmax","head_bitwise_matches_new_u_and_original_base_w"))
            or sp["exact_norm_audits_attempted"]!=1 or sp["exact_norm_audits_completed"]!=1
            or sp["completed_interval_graph_groups"]!=6):
        raise ValueError("strict candidate admission/norm evidence incomplete")
    if (sw["schema"]!="hepta.rank2-optimized-strict.private.v1"
            or sp["private_witness_sha256"]!=refs["strict_witness"]["sha256"]
            or {k:v for k,v in sp.items() if k!="private_witness_sha256"}!=sw["public"]
            or sw["parameter_field_records"]!={"original":cm["original_fields"],"final":cm["final_fields"]}
            or sw["exact_norms"]["unchanged_other_eight_fields"] is not True):
        raise ValueError("strict private/public/parameter linkage mismatch")
    provenance={"adapter:freeze":strict_source["sha256"]}
    for role,prefix in (("strict","adapter"),("original","original"),("global","optimized")):
        provenance.update({prefix+":source:"+k:v for k,v in bundles[role]["hashes"].items()})
    provenance.update({"original:"+k:v for k,v in old.items()})
    provenance.update({"optimized:"+k:v for k,v in new.items()})
    if sw["source_and_input_before"]!=provenance or sw["source_and_input_after"]!=provenance:
        raise ValueError("complete strict source/input provenance differs")
    scalar,answer=gp["scalar"],gw["solver_answer"]
    if (answer["status"]!="rational_candidate_with_global_value_bounds"
            or answer["domain"]["full_positive_domain_covered"] is not True
            or gw["truncation"]["full_positive_domain_covered"] is not True
            or scalar["domain"]!=answer["domain"]):
        raise ValueError("full positive ideal domain is not established")
    L=exact.parse(scalar["global_lower"],nonnegative=True)
    upper=exact.parse(scalar["global_upper"],nonnegative=True)
    if (L!=exact.parse(answer["global_lower"],nonnegative=True)
            or upper!=exact.parse(answer["global_upper"],nonnegative=True) or upper<L
            or exact.parse(scalar["global_gap"],nonnegative=True)!=upper-L
            or exact.parse(answer["gap"],nonnegative=True)!=upper-L
            or exact.parse(scalar["binary64_u_exact_proxy_energy"],nonnegative=True)!=exact.parse(gw["binary64_point_energy"],nonnegative=True)):
        raise ValueError("ideal lower/upper/point witness mismatch")
    value=scalar["u_binary64"]
    if type(value) is not float or not 0<value<=1: raise ValueError("stored finite candidate u invalid")
    u=F(value)
    if u!=exact.parse(gw["u_binary64_exact"],nonnegative=True): raise ValueError("candidate u witness differs")
    if io.array_record(np.asarray([value],dtype="<f8"))!=cm["candidate_arrays"]["u"]:
        raise ValueError("candidate stored-u array identity differs")
    U=exact.parse(sw["exact_norms"]["joint_update_squared"],nonnegative=True)
    if U!=exact.parse(sw["exact_norms"]["body_update_squared"],nonnegative=True)+exact.parse(sw["exact_norms"]["head_update_squared"],nonnegative=True):
        raise ValueError("strict exact energy decomposition differs")
    if type(gw["gram"]) is not list or len(gw["gram"])!=3 or any(type(r) is not list or len(r)!=3 for r in gw["gram"]):
        raise ValueError("full Gram witness shape differs")
    gram=[[exact.parse(x) for x in row] for row in gw["gram"]]
    c=exact.parse(gw["c"],nonnegative=True)
    if c<=0 or c!=exact.parse(answer["c"],nonnegative=True) or c!=exact.parse(gw["truncation"]["c"],nonnegative=True):
        raise ValueError("positive head-square witness differs")
    trace.update(inherited_provenance_bindings=len(provenance),parent_id=cm["parent_id"],
                 finite_pipeline_candidate_evidence_bound=True,strict_energy_recomputed_here=False)
    return {"L":L,"U":U,"u":u,"gram":gram,"c":c,"candidate_manifest":cm,
            "array_manifests":{"input":im["arrays"],"analytic":am["analytic_arrays"],"coefficients":cm["coefficient_arrays"]}}
