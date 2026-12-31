"""Metadata preparation only; never imports or executes experiment modules."""
from pathlib import Path
import ast, base64, hashlib, io, json, zipfile
ROOT = Path(__file__).resolve().parent

def ident(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def create(path, raw):
    with path.open("xb") as stream: stream.write(raw)

def prepare():
    names = ["THEORY_V1_ZH.md", "TRANSACTION_AND_STORAGE_THEORY_V1_ZH.md",
        "quadratic_chart.py", "async_cells.py", "experiment.py", "PROTOCOL_V1.json",
        "wire_process_cleanup_v2.py", "bounded_bundle.py.in", "ROOT_REVIEW_V1.json",
        "NONLINEAR_ASYNC_MATH_PEER_V1_ZH.md", "NONLINEAR_ASYNC_IMPLEMENTATION_PEER_V1_ZH.md",
        "BUNDLE_AND_STORAGE_PEER_V1_ZH.md", "PARTIAL_PROGRESS_V1.diff"]
    members = {}
    for name in names:
        path = ROOT / name
        if path.is_symlink() or not path.is_file(): raise ValueError("source: " + name)
        raw = path.read_bytes()
        if len(raw)>262144: raise ValueError("member cap")
        if name.endswith(".py") or name.endswith(".py.in"): ast.parse(raw)
        members[name] = raw
    review = json.loads(members["ROOT_REVIEW_V1.json"])
    wanted = {n:ident(b) for n,b in members.items() if n!="ROOT_REVIEW_V1.json"}
    if review.get("accepted_for_one_execution") is not True or review.get("reviewed_files")!=wanted:
        raise ValueError("root review does not bind exactly these sources")
    manifest = dict(schema="hepta.async-cells.source-freeze.v1",
        files={n:ident(b) for n,b in sorted(members.items())},
        unique_experiment_id="pft971240-nonlinear-async-cells-colab-v1",
        runs=3, control_groups=8, prepared_execution_count=0)
    freeze=(json.dumps(manifest,sort_keys=True,indent=2)+"\n").encode()
    members["SOURCE_FREEZE.json"]=freeze
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for name,raw in sorted(members.items()):
            info=zipfile.ZipInfo(name,date_time=(2026,12,30,0,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED
            info.external_attr=(0o100400<<16)
            archive.writestr(info,raw)
    packed=buf.getvalue()
    if len(packed)>262144 or sum(map(len,members.values()))>2097152: raise ValueError("archive cap")
    template=members["bounded_bundle.py.in"].decode()
    for token in ("__ARCHIVE_B64__","__ARCHIVE_SHA256__","__FREEZE_SHA256__"):
        if template.count(token)!=1: raise ValueError("template token")
    bundle=(template.replace("__ARCHIVE_B64__",base64.b64encode(packed).decode())
        .replace("__ARCHIVE_SHA256__",hashlib.sha256(packed).hexdigest())
        .replace("__FREEZE_SHA256__",hashlib.sha256(freeze).hexdigest())).encode()
    ast.parse(bundle)
    if len(bundle)>262144: raise ValueError("Colab source cap")
    record=dict(schema="hepta.async-cells.bundle-build.v1",source_freeze=ident(freeze),
        source_archive=ident(packed),bundle=ident(bundle),member_count=len(members),
        source_uncompressed_bytes=sum(map(len,members.values())),scientific_executions=0,
        preparation="byte reads, identities, AST parsing, deterministic archive, token substitution only")
    create(ROOT/"SOURCE_FREEZE.json",freeze)
    create(ROOT/"SOURCE_PAYLOAD_V1.zip",packed)
    create(ROOT/"bundle.py",bundle)
    create(ROOT/"BUNDLE_MANIFEST_V1.json",(json.dumps(record,sort_keys=True,indent=2)+"\n").encode())
    print(json.dumps(record,sort_keys=True))

if __name__=="__main__": prepare()
