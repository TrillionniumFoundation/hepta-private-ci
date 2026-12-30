"""Build an exact public-only snapshot. No candidate import or science execution."""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229")
OWN = ROOT/"content_ndu_gradient_publication_v1"
CANON = "research/ndu_portfolio_continuation_20261229/natural_inputs/content_ndu_gradient_v1"
ALLOWED = {".py",".md",".json",".jsonl",".log",".patch",".txt"}
FORBIDDEN_NAMES = {"INPUT_MANIFEST.json","PRIVATE_INPUT_MANIFEST.json"}
PUBLIC_AUTHORIZATION_NOTE = "Root authorized exactly one fixed-row pure-stdlib preparation after source and input identity checks"
SECRET_KEYS = {"access_token","refresh_token","password","cookie","authorization","kernel_key","lease_key","session_key"}
GROUPS = [
 ("inherited_dependencies","chore(research): retain exact HCSN and scalar dependencies"),
 ("science_data","feat(research): bind train batch4 and original HCSN checkpoints"),
 ("science_evidence","feat(research): retain bounded content gradient evidence"),
 ("science_differentiation","feat(research): qualify real content NDU derivatives"),
 ("frozen_metadata","chore(research): bind completed scalar prerequisites and run"),
 ("transport_runtime","chore(research): retain bounded content qualification transport"),
 ("transport_launcher","chore(research): retain exact launch and bundle construction"),
 ("source_history","chore(research): retain pre-execution content source revisions"),
 ("source_reviews","docs(research): retain independent content source reviews"),
 ("source_data_audit","docs(research): retain natural data and source audit history"),
 ("prepare","chore(research): retain exact train-only batch preparation evidence"),
 ("routing","chore(research): retain current provider and environment evidence"),
 ("actual_originals","test(research): retain unique real content gradient results"),
 ("public_audit","test(research): retain 994 existing-evidence audit checks"),
 ("tensor_audit_readers","test(research): add exact saved-tensor audit readers"),
 ("tensor_audit_arithmetic","test(research): retain independent saved-gradient arithmetic"),
 ("tensor_audit_actual","test(research): retain 3331 saved-tensor review results"),
 ("publication_history","chore(research): retain public snapshot preparation history"),
 ("documentation","docs(research): explain content gradient results and boundaries"),
]


def identity(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def json_bytes(value):
    return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()


def safe_json(value, trail=""):
    if isinstance(value,dict):
        for key,part in value.items():
            is_public_note = key.lower()=="authorization" and part==PUBLIC_AUTHORIZATION_NOTE
            if key.lower() in SECRET_KEYS and not is_public_note and part not in (None,"",False,"REDACTED","[REDACTED]"):
                raise ValueError("credential-like JSON field requires review: "+trail+"/"+key)
            safe_json(part,trail+"/"+key)
    elif isinstance(value,list):
        for part in value:
            safe_json(part,trail+"[]")


def main():
    config_path = OWN/"PUBLICATION_INPUTS_V2.json"
    config_raw = config_path.read_bytes()
    config = json.loads(config_raw)
    snapshot = OWN/"snapshot_v2"
    if snapshot.exists():
        raise ValueError("new isolated publication snapshot required")
    pending,public_map,source_aliases = {},[],{}
    def add(relative,source,group,nonmechanical,expected=None):
        if relative in pending or group not in dict(GROUPS):
            raise ValueError("duplicate destination or unknown logical group")
        p = Path(source)
        if not p.is_file() or p.is_symlink() or p.stat().st_size>4*1024*1024:
            raise ValueError("bounded regular original required: "+str(p))
        if p.suffix not in ALLOWED or p.name in FORBIDDEN_NAMES:
            raise ValueError("private payload/input manifest is not a publication file")
        raw = p.read_bytes()
        if expected is not None and identity(raw)!=expected:
            raise ValueError("original byte identity changed")
        if p.suffix==".json":
            safe_json(json.loads(raw))
        if p.suffix==".jsonl":
            for line in raw.splitlines():
                safe_json(json.loads(line))
        pending[relative] = dict(raw=raw,source_path=str(p),group=group,
                                nonmechanical_lines=nonmechanical)
    for row in config["public_files"]:
        rel = row["relative_path"]
        if rel.startswith("sources/"):
            target = "frozen_repo/"+rel[len("sources/"):]
            parts = target.split("/")
            name = parts[-1]
            if "/science_repo/" in target:
                if "/content_ndu_gradient_v1/" not in target or name=="qualified_implicit_ndu.py":
                    group,n = "inherited_dependencies",0
                elif name in {"model_data.py","prepare_train_batch4.py","PRE_RUN_PROTOCOL_V1_ZH.md"}:
                    group,n = "science_data",row["lines"]
                elif name in {"gradient_checks.py","qualify_content.py"}:
                    group,n = "science_differentiation",row["lines"]
                else:
                    group,n = "science_evidence",row["lines"]
                source_aliases[rel[len("sources/science_repo/"):]] = target
            elif target.startswith("frozen_repo/transport/"):
                if name in {"TRANSPORT_DRIVER.py","transport_io.py","TRANSPORT_PROTOCOL_V1_ZH.md"}:
                    group,n = "transport_runtime",row["lines"]
                else:
                    group,n = "transport_launcher",0 if name=="completion_control_supervisor_v1.py" else row["lines"]
            else:
                group,n = "frozen_metadata",0
        else:
            target,group,n = "actual_rog_v1/"+rel,"actual_originals",0
        add(target,row["source_path"],group,n,dict(bytes=row["bytes"],sha256=row["sha256"]))
        public_map.append(dict(original_member=rel,publication_relative=CANON+"/"+target,
            original_path=row["source_path"],**identity(pending[target]["raw"])))
    if len(public_map)!=59 or sum(r["original_member"].startswith("sources/") for r in public_map)!=31:
        raise ValueError("exact fifty-six originals plus three sidecars / thirty-one source items")
    for row in config["extras"]:
        add(row["target"],row["source_path"],row["group"],row["nonmechanical_lines"],
            dict(bytes=row["bytes"],sha256=row["sha256"]))
    def generated(name,value):
        raw = json_bytes(value)
        safe_json(value)
        if name in pending:
            raise ValueError("duplicate generated metadata")
        pending[name] = dict(raw=raw,source_path=None,group="documentation",nonmechanical_lines=0)
    sidecars = {"ARTIFACT_MANIFEST.json","ARTIFACT_REVIEW.json","ROG_RUN_RECEIPT.json"}
    for row in public_map:
        row["original_public_zip_member"] = row["original_member"] not in sidecars
    if sum(row["original_public_zip_member"] for row in public_map)!=56:
        raise ValueError("original public zip member count")
    generated("PUBLIC_ARTIFACT_MAP_V1.json",dict(
        schema="hepta.content-gradient-public-artifact-map.v1",
        original_public_zip_members=56,safe_sidecars=3,packet_source_items=31,files=public_map))
    old_freeze = json.loads(pending["source_history/qualification_v1/SOURCE_FREEZE_V1.json"]["raw"])
    history_map = []
    for row in old_freeze["files"]:
        target = source_aliases[row["relative_path"]]
        expected = dict(bytes=row["bytes"],sha256=row["sha256"])
        if identity(pending[target]["raw"])!=expected:
            target = "source_history/qualification_v1/gradient_checks.py"
        if identity(pending[target]["raw"])!=expected:
            raise ValueError("V1 source cannot be reconstructed from exact single copies")
        history_map.append(dict(original_relative_path=row["relative_path"],
                                publication_relative=CANON+"/"+target,**expected))
    if len(history_map)!=14:
        raise ValueError("complete original fourteen-source V1 history")
    generated("SOURCE_HISTORY_MAP_V1.json",dict(
        schema="hepta.content-gradient-source-history-map.v1",v1_source_count=14,
        unchanged_sources_shared_with_actual_v2=True,files=history_map))
    artifact = json.loads(pending["actual_rog_v1/ARTIFACT_REVIEW.json"]["raw"])
    archives = {key:{name:row[name] for name in
        ("path","bytes","sha256","member_count","crc_verified","all_members_match_original")}
        for key,row in artifact["archives"].items()}
    if len(archives)!=9 or sum(row["bytes"] for row in archives.values())!=16204660:
        raise ValueError("nine original archives identity inventory")
    opaque = {}
    for name in ("source.py","PACKET.json","PRIVATE_INPUT_MANIFEST.json"):
        path = ROOT/"execution/content_ndu_gradient_bundle_v1"/name
        opaque[name] = dict(path=str(path),**identity(path.read_bytes()))
    generated("RETAINED_ARTIFACT_IDENTITIES_V1.json",dict(
        schema="hepta.content-gradient-retained-artifact-identities.v1",
        archives=archives,opaque_transport_and_private_manifest=opaque,
        archive_payloads_copied_to_publication=False,private_tensor_count=38,
        private_input_count=8,archive_crc_is_original_collector_evidence=True,
        new_tensor_deserializations=0,new_model_calls=0,new_scientific_runs=0))
    generated("PUBLICATION_INPUTS_V2.json",config)
    groups = []
    for name,message in GROUPS:
        selected = [value for value in pending.values() if value["group"]==name]
        nonmechanical = sum(value["nonmechanical_lines"] for value in selected)
        if not selected or nonmechanical>=500:
            raise ValueError("nonempty logical group must remain below 500 handwritten lines: "+name)
        groups.append(dict(name=name,message=message,file_count=len(selected),nonmechanical_lines=nonmechanical))
    snapshot.mkdir()
    directory = snapshot/CANON
    files = []
    for relative,value in sorted(pending.items()):
        if Path(relative).is_absolute() or ".." in Path(relative).parts:
            raise ValueError("safe publication path")
        target = directory/relative
        target.parent.mkdir(parents=True,exist_ok=True)
        with target.open("xb") as stream:
            stream.write(value["raw"])
        if target.read_bytes()!=value["raw"]:
            raise ValueError("snapshot exact readback")
        raw = value["raw"]
        files.append(dict(relative_path=CANON+"/"+relative,source_path=str(target),
            original_path=value["source_path"],snapshot_path=str(target),**identity(raw),
            git_blob_sha1=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest(),
            group=value["group"],lines=len(raw.splitlines()),
            nonmechanical_lines=value["nonmechanical_lines"],publication_precondition="absent"))
    manifest = dict(schema="hepta.publication-manifest.v1",
        canonical_research_directory=CANON,source_directory=str(snapshot),
        destination_directory=CANON,files=files,file_count=len(files),
        total_bytes=sum(row["bytes"] for row in files),groups=groups,
        manifest_self_group="documentation",required_base_main=None,
        publication_preconditions=dict(default="absent",remote_update="normal fast-forward only by sole publisher"),
        expected_existing_git_blobs={},science_source_count=14,packet_source_count=31,
        original_public_member_count=56,safe_sidecar_count=3,
        original_public_all_preserved=True,public_member_map="PUBLIC_ARTIFACT_MAP_V1.json",
        private_payload_files=0,scientific_reexecution=False,
        mechanical_inherited_source_count=7,
        boundary_flags=dict(initial_state_fixed_half=True,training_updates=0,native_calls=0,
            model_forwards=28,paired_multimodal_context=False,quality_advantage_claim=False,
            original_science_aggregate_memory_cap_proven=False,private_tensors_published=False),
        qualification=dict(bytes=67358,sha256="f353c465399270c6466348a18eb3d23d6b2f5fd6516d7ffd5155e5ffc49c5dc9"),
        independent_reviews=dict(public_checks=994,saved_tensor_checks=3331,both_readonly=True))
    manifest_path = directory/"PUBLICATION_MANIFEST_V2.json"
    manifest_path.write_bytes(json_bytes(manifest))
    receipt = dict(schema="hepta.content-gradient-publication-prepare.v1",passed=True,
        file_count=len(files),total_bytes=manifest["total_bytes"],groups=groups,
        manifest=dict(path=str(manifest_path),**identity(manifest_path.read_bytes())),
        readme=dict(path=str(directory/"README_ZH.md"),**identity((directory/"README_ZH.md").read_bytes())),
        source_directory=str(snapshot),original_public_count=56,safe_sidecar_count=3,
        model_calls=0,native_calls=0,tensor_deserializations=0,scientific_runs=0,
        private_payload_files_copied=0,git_operations=0)
    receipt_path = OWN/"PREPARE_RECEIPT_V2.json"
    with receipt_path.open("xb") as stream:
        stream.write(json_bytes(receipt))
    print(json.dumps(dict(receipt=dict(path=str(receipt_path),**identity(receipt_path.read_bytes())),
        manifest=receipt["manifest"],readme=receipt["readme"],file_count=len(files),
        total_bytes=manifest["total_bytes"],groups=groups),sort_keys=True))


if __name__=="__main__":
    main()
