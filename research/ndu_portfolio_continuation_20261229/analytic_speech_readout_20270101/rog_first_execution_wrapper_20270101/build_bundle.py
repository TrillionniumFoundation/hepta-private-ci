"""Build reviewable request files locally; never contact a host or run science."""
import argparse
import ast
import base64
import hashlib
import json
import os
from pathlib import Path

NAMES = {"stage.py","run_once.py","runner_common.py","collect_evidence.py","review_result.py",
         "supervisor.py","PLAN.private.json","PRIVATE_INPUT_MANIFEST.json"}
REFERENCE = {
    "SOURCE_FREEZE_REFERENCE.json": (9117,"9915839bf3ce1bb8ac491863471ef4de5962fa853928d27b72334f088e941474"),
    "PRIVATE_INPUT_MANIFEST.json": (4554,"faa6feb95b3d8f8cd43539bb9eb52f77e831b5b6686851322d0326f92e8c92d0"),
    "supervisor.py": (7348,"93f7bdc11eb7f1fc60ef07683aa40f2c3680a1b6616106c3beefafa3d5375278")}


def identity(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def encode(value):
    return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()


def put(path,body):
    with path.open("xb") as stream:
        stream.write(body); stream.flush(); os.fsync(stream.fileno())
    if path.read_bytes() != body:
        raise ValueError("local draft readback")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source",required=True)
    parser.add_argument("--output",required=True)
    args = parser.parse_args()
    source,output = Path(args.source),Path(args.output)
    bodies = {}
    parsed_lines = {}
    for name in sorted(NAMES):
        path = source/name
        if path.is_symlink() or not path.is_file():
            raise ValueError("regular draft source")
        raw = path.read_bytes()
        if not 0<len(raw)<=262144:
            raise ValueError("bounded wrapper source")
        if name.endswith(".py"):
            ast.parse(raw.decode(),filename=name)
            parsed_lines[name] = len(raw.splitlines())
        bodies[name] = raw
    for name,(size,sha) in REFERENCE.items():
        raw = (source/name).read_bytes()
        if identity(raw) != {"bytes":size,"sha256":sha}:
            raise ValueError("exact recovered original reference: "+name)
    science = json.loads((source/"SOURCE_FREEZE_REFERENCE.json").read_bytes())
    paths = [row["path"] for row in science["files"]]
    if len(paths) != 36 or len(set(paths)) != 36 or sum(row["bytes"] for row in science["files"]) != 227917:
        raise ValueError("36 original sources with path fields")
    plan = json.loads(bodies["PLAN.private.json"])
    original = json.loads(bodies["PRIVATE_INPUT_MANIFEST.json"])
    rows = original["files"]
    if len(rows) != 15 or sum(x["bytes"] for x in rows) != 3321815:
        raise ValueError("original 14 inputs and source archive reference")
    input_rows = [x for x in rows if x["name"] != "SOURCE.tar.gz"]
    if len(input_rows) != 14 or sum(x["bytes"] for x in input_rows) != 3248049:
        raise ValueError("original input count and size")
    frozen = dict(schema="hepta.analytic-readout-wrapper-source.v1",
        files={name:identity(raw) for name,raw in sorted(bodies.items())},
        scientific_source_freeze_sha256=REFERENCE["SOURCE_FREEZE_REFERENCE.json"][1],
        supervisor_original_unchanged=True,source_only_stage=True,automatic_scientific_retry=False,
        exact_private_locator_plan_included=True)
    frozen_raw = encode(frozen)
    frozen_sha = identity(frozen_raw)["sha256"]
    stage_packet = dict(schema="hepta.analytic-readout-rog-stage.v1",
        wrapper_freeze_base64=base64.b64encode(frozen_raw).decode(),
        files_base64={name:base64.b64encode(raw).decode() for name,raw in sorted(bodies.items())})
    stage_stdin = json.dumps(stage_packet,sort_keys=True,separators=(",",":"))
    if len(stage_stdin.encode()) > 1048576:
        raise ValueError("source-only stage request bound")
    common = dict(host="rog",cpu_quota_percent=100,memory_max_bytes=2147483648,nice=15)
    stage = dict(common,executable="/usr/bin/python3",
        args=["-I","-B","-c",bodies["stage.py"].decode(),frozen_sha],stdin=stage_stdin,
        idempotency_key="analytic-readout-9915839-288d085a-rog-stage-v1",timeout_seconds=30)
    scientific = dict(common,executable=plan["python"],
        args=["-I","-B",str(Path(plan["root"])/"run_once.py"),"--wrapper-freeze-sha256",frozen_sha],
        idempotency_key="analytic-readout-9915839-288d085a-rog-science-v1",timeout_seconds=600)
    output.mkdir(mode=0o700,exist_ok=False)
    os.umask(0o077)
    for name,raw in bodies.items():
        put(output/name,raw)
    put(output/"WRAPPER_FREEZE.json",frozen_raw)
    put(output/"STAGE_REQUEST.private.json",encode(stage))
    put(output/"SCIENCE_REQUEST.private.json",encode(scientific))
    review = dict(schema="hepta.analytic-readout-rog-wrapper-draft-review.v1",
        wrapper_freeze=identity(frozen_raw),wrapper_files=len(bodies),
        wrapper_bytes=sum(len(x) for x in bodies.values()),python_ast_lines=parsed_lines,
        original_reference_identities={name:{"bytes":size,"sha256":sha} for name,(size,sha) in REFERENCE.items()},
        scientific_files=36,scientific_source_bytes=227917,scientific_freeze_path_field="path",
        original_inputs=14,original_input_bytes=3248049,stage_stdin_bytes=len(stage_stdin.encode()),
        stage_request=identity((output/"STAGE_REQUEST.private.json").read_bytes()),
        scientific_request=identity((output/"SCIENCE_REQUEST.private.json").read_bytes()),
        checks="Local AST parsing and exact recovered-reference bytes only; no module execution, models, remote stage or scientific run.",
        scientific_runs=0,neural_calls=0,inverse_solves=0,host_calls=0,
        execution_authorization_not_implied_by_this_draft=True,
        prior_cloud_request_replayed=False,automatic_scientific_retry=False)
    put(output/"DRAFT_REVIEW.json",encode(review))
    print(json.dumps(review,sort_keys=True))


if __name__ == "__main__":
    main()
