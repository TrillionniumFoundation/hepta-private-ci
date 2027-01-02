"""Synthetic privacy/retention boundary checks; no private bank or scientific imports."""
import argparse
import json
from pathlib import Path
import tempfile
import zipfile
from common import identity,write,canonical
from public_projection import project_document,project_value,verify_public,ProjectionBound
from collect_evidence import collect

WORDS=("3f847ae147ae147b","3f747ae147ae147b","3f647ae147ae147b","3f547ae147ae147b","3f447ae147ae147b")


def witness():
    return dict(schema="hepta.committed-paired-cell-witness.v1",
        bank_raw_sha256="a"*64,rows=[dict(capture_id="synthetic-capture",
            image_mse=WORDS[0],video_frame_mse=list(WORDS[1:]))])


def plan_for(root):
    return dict(root=str(root),python="/TASK_PYTHON",
        original_inputs={"synthetic":"/ORIGINAL_INPUT"})


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    destination=Path(args.output)
    if destination.exists():
        raise ValueError("create-only qualification receipt")
    here=Path(__file__).resolve().parent
    source_before={name:identity((here/name).read_bytes()) for name in
        ("qualify_projection.py","common.py","public_projection.py","collect_evidence.py")}
    cases=[]
    dummy=plan_for(Path("/TASK_RUN"))
    payload=dict(schema="synthetic-only.value",law_witness=witness(),
                 host_seconds=0.125,selected_key="synthetic-plan")
    examples=[("direct",payload),("independent_schema",witness()),
              ("bare_atom",witness()["rows"][0])]
    for depth in range(1,7):
        nested=payload
        for _ in range(depth):
            nested=dict(value_json=json.dumps(nested,sort_keys=True))
        examples.append(("JSON_string_depth_"+str(depth),nested))
    unicode_string=json.dumps(witness()).replace("schema",r"\u0073chema")
    examples += [("escaped_key",dict(value_json=unicode_string)),
                 ("repr_string",dict(value_json=repr(witness()))),
                 ("exception_string",dict(error="example: "+json.dumps(witness()))),
                 ("malformed_string",dict(value_json='{"law_witness":'+json.dumps(witness())[:-1])),
                 ("isolated_word",dict(value=WORDS[0]))]
    for name,example in examples:
        raw=(json.dumps(example,sort_keys=True,indent=2)+"\n").encode()
        original_pin=identity(raw)
        public,info=project_document(raw,dummy)
        if any(word.encode() in public for word in WORDS) or identity(raw)!=original_pin:
            raise AssertionError("private atom word escaped or original changed")
        envelope=json.loads(public)
        verify_public(envelope["projection"])
        if info["representation"]=="original_bytes":
            raise AssertionError("private fixture silently published as original")
        cases.append(dict(case=name,passed=True,redactions=info["redactions"]))
    safe=dict(schema="synthetic-only.paid-work",past_query_host_seconds=[0.125,0.25],
              complete=True,query_digest="b"*64)
    safe_raw=(json.dumps(safe,sort_keys=True,indent=2)+"\n").encode()
    projected,info=project_document(safe_raw,dummy)
    if projected!=safe_raw or info["representation"]!="original_bytes":
        raise AssertionError("safe receipt original bytes were changed")
    cases.append(dict(case="safe_receipt_exact_original_bytes",passed=True))
    for raw in (b'{"x":1,"x":2}',b'{"x":NaN}'):
        try:
            project_document(raw,dummy)
        except ValueError:
            cases.append(dict(case="invalid_JSON_withheld_"+str(len(cases)),passed=True))
        else:
            raise AssertionError("ambiguous JSON accepted")
    nested=payload
    for _ in range(60):
        nested={"child":nested}
    try:
        project_value(nested,dummy)
    except ProjectionBound:
        cases.append(dict(case="depth_bound_withholds_original",passed=True))
    else:
        raise AssertionError("depth cap missing")
    private_path="/"+"home"+"/synthetic-person/task"
    public,_=project_document(json.dumps({private_path:{"location":private_path}}).encode(),dummy)
    if private_path.encode() in public:
        raise AssertionError("private key or locator escaped")
    cases.append(dict(case="private_keys_and_values",passed=True))
    for reverse in (False,True):
        pairs=[("law_witness",witness()),("law_witness_omitted",{"existing":"preserve"})]
        if reverse:
            pairs.reverse()
        raw=json.dumps(dict(pairs)).encode()
        try:
            project_document(raw,dummy)
        except ProjectionBound:
            cases.append(dict(case="projected_target_collision_order_"+str(int(reverse)),passed=True))
        else:
            raise AssertionError("projected target silently overwrote an existing key")
    with tempfile.TemporaryDirectory(prefix="r5-projection-fixture-") as temporary:
        root=Path(temporary)
        original=(json.dumps(dict(value=payload,controller=dict(value_json=json.dumps(payload)),
            own_receipt_json=json.dumps(dict(value=payload,host_seconds=0.125))),
            sort_keys=True,indent=2)+"\n").encode()
        leaf=root/"results"/"normal_0"
        leaf.mkdir(parents=True)
        (leaf/"RESULT.json").write_bytes(original)
        (leaf/"PAID_WORK_RECEIPT.json").write_bytes(safe_raw)
        (leaf/"owner.sqlite3").write_bytes(b"synthetic database only:"+canonical(payload))
        (leaf/"private").mkdir()
        (leaf/"private"/"outputs.bin").write_bytes(b"synthetic non-media bytes")
        (root/"scientific.stderr.log").write_bytes(b"synthetic raw log:"+canonical(payload))
        (root/"results"/"unrecognized_bank.json").write_bytes(canonical(witness()))
        originals={str(p.relative_to(root)):p.read_bytes() for p in root.rglob("*") if p.is_file()}
        receipt=collect(root,plan_for(root),scientific_quiescent=True)
        with zipfile.ZipFile(root/"PRIVATE_EVIDENCE.zip") as archive:
            for name,body in originals.items():
                if archive.read(name)!=body or (root/name).read_bytes()!=body:
                    raise AssertionError("private original or own receipt altered")
        with zipfile.ZipFile(root/"PUBLIC_EVIDENCE.zip") as archive:
            names=archive.namelist()
            if any(name.endswith((".bin",".sqlite3",".log")) for name in names):
                raise AssertionError("binary or raw log published")
            for name in names:
                if any(word.encode() in archive.read(name) for word in WORDS):
                    raise AssertionError("nested witness escaped public archive")
        cases.append(dict(case="complete_private_archive_and_safe_public_projection",
            passed=True,fixture_originals=len(originals),
            private_member_byte_identity_verified=True,public_members=receipt["public_members"]))
    source_after={name:identity((here/name).read_bytes()) for name in source_before}
    if source_before!=source_after:
        raise AssertionError("qualification source changed while checking")
    result=dict(schema="hepta.r5.wrapper-projection-qualification.v1",passed=True,cases=cases,
        sources=source_before,source_prepost_equal=True,
        synthetic_fixtures_only=True,private_training_bank_read=False,
        R5_scientific_entry_executed=False,model_calls=0,inverse_solves=0,H_calls=0,
        scientific_qualification_or_quality_result=False)
    write(destination,result)
    print(json.dumps(dict(passed=True,cases=len(cases),receipt=identity(destination.read_bytes()),
                         scientific_runs=0),sort_keys=True))


if __name__=="__main__":
    main()
