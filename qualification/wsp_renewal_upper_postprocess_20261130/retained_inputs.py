"""Bind one collected stratum to the original cohort, draw and four-code owner."""
import cloud_assembly as A
import cloud_collection as C
import upper_cohort as U


def bind(prior,cloud_raw,ordinal,work,budget):
    if type(ordinal) is not int or not 0<=ordinal<4:
        raise ValueError("one prespecified stratum ordinal")
    cb,cr,cm,cp=prior["cohort"];db,dr,dm,dp=prior["draw"];ab,ar,am,ap=prior["assembly"]
    cohort,draw,seal,assembly=map(U.decode,(cm["COHORT_SEAL.json"],dm["DRAW_SEAL.json"],
        am["FOUR_CODE_SEAL.json"],am["ASSEMBLY.json"]))
    spec=C.pin(cloud_raw)
    if (cr["schema"]!="hepta-fixed-upper-cohort-job-v1" or cr["result"]!=cohort
            or dr["schema"]!="hepta-fixed-upper-draw-job-v1" or dr["result"]!=draw
            or dr["entropy_calls"]!=1 or any(dr["original_work"].values())
            or ar["schema"]!="hepta-fixed-upper-four-code-job-v1" or ar["result"]!=seal
            or any(ar["original_work"].values()) or ar["entropy_calls"]!=0 or ar["jobs_submitted"]!=0
            or dr["sources"]["prerequisites"]["cohort"]["original_final_sha256"]!=cb["original_final_sha256"]
            or any(ar["sources"]["prerequisites"][k]["original_final_sha256"]!=v
                for k,v in (("cohort",cb["original_final_sha256"]),("draw",db["original_final_sha256"])))
            or dp["cloud_protocol"]!=spec or ap["cloud_protocol"]!=spec
            or ap["source_bundle"]!=dp["source_bundle"]):
        raise ValueError("complete original owned prerequisite family")
    originals=dict(protocol=cloud_raw,cohort=cm["COHORT_SEAL.json"],history=cm["HISTORY_UNION.json"],
        draw=dm["DRAW_SEAL.json"],worlds=dm["WORLDS_FROZEN.json"],entropy=dm["ENTROPY.bin"])
    expected=dict(pins={k:C.pin(v) for k,v in originals.items()},
        controller_request_sha256=draw["controller_request_sha256"],draw_protocol_sha256=dr["protocol_sha256"],
        cohort_owner_final_sha256=cb["original_final_sha256"],draw_owner_final_sha256=db["original_final_sha256"])
    p,c,parts,blocks=A.bind(**{k+"_raw":v for k,v in originals.items() if k!="entropy"},
        entropy=originals["entropy"],expected=expected,work=work,budget=budget)
    if (seal["schema"]!="hepta-fixed-upper-owned-four-code-seal-v1"
            or seal["assembly"]!=C.pin(am["ASSEMBLY.json"]) or seal["scientific_protocol"]!=spec
            or seal["source_bundle"]!=ap["source_bundle"] or seal["all_four_actual_code_bytes_verified"] is not True
            or seal["original_cohort_owner_final_sha256"]!=cb["original_final_sha256"]
            or seal["original_draw_owner_final_sha256"]!=db["original_final_sha256"]
            or assembly["schema"]!="hepta-fixed-upper-four-code-assembly-v1"
            or any(assembly[k]!=expected[k] for k in ("controller_request_sha256","cohort_owner_final_sha256","draw_owner_final_sha256"))
            or assembly["whole_original_pins"]!=expected["pins"]
            or assembly["source_files"]!=p["files"] or assembly["source_bundle"]!=ap["source_bundle"]
            or assembly["bootstrap_sha256"]!=ap["bootstrap"]["sha256"]
            or assembly["assembler_sha256"]!=ap["research_dependencies"]["cloud_assembly"]["sha256"]
            or assembly["all2048_to_four_partition_bytes_checked"] is not True
            or len(assembly["jobs"])!=4 or len(seal["programs"])!=4):
        raise ValueError("complete original assembly/source seal")
    if len(cm["HEADS.f64"])!=9408 or C.pin(cm["HEADS.f64"])!=cohort["complete_heads"]:
        raise ValueError("original complete six-head words")
    for i,((fit,domain),job,program) in enumerate(zip(A.STRATA,assembly["jobs"],seal["programs"])):
        header=dict(schema="hepta-upper-cloud-job-v1",status="FROZEN_FOR_ONE_STUDY",fit=fit,domain=domain,
            protocol_sha256=spec["sha256"],cohort_sha256=C.pin(originals["cohort"])["sha256"],
            history_sha256=C.pin(originals["history"])["sha256"],worlds_sha256=C.pin(originals["worlds"])["sha256"],
            entropy_table_sha256=C.pin(originals["entropy"])["sha256"],
            resource_admission_sha256=p["resource_admission"]["sha256"],
            controller_seal_sha256=C.pin(originals["draw"])["sha256"],
            controller_request_sha256=expected["controller_request_sha256"],partition=parts[i],
            source_bundle=ap["source_bundle"],entry="cloud_entry.py",entry_sha256=p["files"]["cloud_entry.py"]["sha256"])
        start=(0 if fit==11 else 3)*1568;words=cm["HEADS.f64"]
        private={"parent.json.gz":cm["PARENT_"+str(fit)+".model.json.gz"],"direct_head.f64":words[start+1568:start+3136],
                 "bp_head.f64":words[start+3136:start+4704],"seeds.bin":blocks[i]}
        raw=am["JOB_"+str(i)+".py"]
        if (job["ordinal"]!=i or (job["fit"],job["domain"])!=(fit,domain) or job["header"]!=header
                or program!={"ordinal":i,"filename":"JOB_"+str(i)+".py",**C.pin(raw)}
                or job["code"]!=C.pin(raw) or len(raw)>262144
                or job["complete_private_inputs"]!={k:C.pin(v) for k,v in private.items()}):
            raise ValueError("original four exact code/header/input family")
        C.tick(work,budget,"original_complete_programs_bound")
    job=assembly["jobs"][ordinal];rows=U.decode(dm["WORLDS_FROZEN.json"])["cases"][ordinal*512:(ordinal+1)*512]
    rows_raw=C.canonical(rows)+b"\n"
    parent=U.model(cm["PARENT_"+str(job["fit"])+".model.json.gz"],p["cases"][str(job["fit"])]["parent"],
        work,budget,"original retained parent")
    family=dict(scientific_protocol=spec,cohort_sha256=C.pin(originals["cohort"])["sha256"],
        worlds_sha256=C.pin(originals["worlds"])["sha256"],entropy_table_sha256=C.pin(originals["entropy"])["sha256"],
        original_cohort_owner_final_sha256=cb["original_final_sha256"],
        original_draw_owner_final_sha256=db["original_final_sha256"],
        original_assembly_owner_final_sha256=ab["original_final_sha256"],
        source_bundle=ap["source_bundle"],original_four_codes=[x["code"] for x in assembly["jobs"]])
    budget()
    return job,rows_raw,C.pin(C.canonical(parent))["sha256"],family
