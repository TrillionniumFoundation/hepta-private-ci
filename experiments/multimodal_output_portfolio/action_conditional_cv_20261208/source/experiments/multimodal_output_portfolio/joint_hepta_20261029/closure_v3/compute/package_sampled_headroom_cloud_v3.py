"""Create one bounded cloud entry for qualification or a complete source block."""

import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import tarfile


PREFIX = "experiments/multimodal_output_portfolio/joint_hepta_20261029"
CHECKPOINT_SHA = "8c9886d38db879fe86a6904e1c19ba19f5ed604d5db89231ef9adf4d5277c9e0"

BOOTSTRAP = r'''
import base64,hashlib,io,json,os,pathlib,platform,resource,ssl,subprocess,sys,tarfile,time,traceback,urllib.request
started=time.perf_counter()
def cpu():
    values=[resource.getrusage(kind) for kind in (resource.RUSAGE_SELF,resource.RUSAGE_CHILDREN)]
    return sum(value.ru_utime+value.ru_stime for value in values)
started_cpu=cpu()
base=pathlib.Path.cwd()/TASK_ID;base.mkdir(exist_ok=False)
def sha(path):return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()
def write(path,value):
    with pathlib.Path(path).open('x') as stream:
        json.dump(value,stream,indent=2,sort_keys=True,allow_nan=False);stream.write('\n')
failure=None;child=None;result=None;downloads=[]
environment=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',VECLIB_MAXIMUM_THREADS='1')
try:
    payload=base64.b64decode(PAYLOAD_B64,validate=True)
    if hashlib.sha256(payload).hexdigest()!=PAYLOAD_SHA:raise ValueError('Transport payload changed')
    with tarfile.open(fileobj=io.BytesIO(payload),mode='r:xz') as archive:
        seen=set()
        for member in archive.getmembers():
            relative=pathlib.PurePosixPath(member.name)
            if relative.is_absolute() or '..' in relative.parts or not member.isfile() or member.name in seen:
                raise ValueError('Canonical unique regular payload members required')
            seen.add(member.name);path=base.joinpath(*relative.parts);path.parent.mkdir(parents=True,exist_ok=True)
            with path.open('xb') as stream:stream.write(archive.extractfile(member).read())
    source=base/'source';manifest=source/'FINAL_SOURCE_MANIFEST.json'
    if sha(manifest)!=SOURCE_SHA:raise ValueError('Source manifest changed')
    files=json.loads(manifest.read_text())['files']
    if {str(p.relative_to(source)) for p in source.rglob('*') if p.is_file() and p!=manifest}!=set(files):
        raise ValueError('Source inventory changed')
    for name,pin in files.items():
        if sha(source/name)!=pin:raise ValueError('Source file changed: '+name)
    protocol=source/PREFIX/'closure_v3/SAMPLED_INNOVATION_HEADROOM_PROTOCOL_V3.json'
    if sha(protocol)!=PROTOCOL_SHA:raise ValueError('Scientific protocol changed')
    checkpoint_manifest=base/'inputs/CHECKPOINTS.json'
    if sha(checkpoint_manifest)!=CHECKPOINT_SHA:raise ValueError('Four-ancestor input pins changed')
    if PHASE=='qualification':
        command=[sys.executable,str(source/PREFIX/'closure_v3/compute/run_sampled_headroom_cloud_qualification_v3.py'),
            '--source-manifest',str(manifest),'--source-sha256',SOURCE_SHA,'--output',str(base/'qualification')]
        result_path=base/'qualification/TEST_RESULT.json'
    else:
        qualification=base/'admission/TEST_RESULT.json'
        if sha(qualification)!=QUALIFICATION_SHA:raise ValueError('Actual cloud qualification pin changed')
        entries=json.loads(checkpoint_manifest.read_text())['checkpoints']
        for entry in entries:
            if entry['original_commit']!='7db3b8347080326ded0cba037fc770df76c94a6a':raise ValueError('Ancestor commit changed')
            relative=pathlib.PurePosixPath(entry['path'])
            original=pathlib.PurePosixPath(entry['original_path'])
            if relative.is_absolute() or '..' in relative.parts or original.is_absolute() or '..' in original.parts:
                raise ValueError('Canonical checkpoint paths required')
            url='https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/'+entry['original_commit']+'/'+entry['original_path']
            request=urllib.request.Request(url,headers={'User-Agent':'HeptaSampledHeadroom/closure-v3'})
            with urllib.request.urlopen(request,timeout=30,context=ssl.create_default_context()) as response:
                if not response.geturl().startswith('https://'):raise ValueError('Non-HTTPS redirect')
                data=response.read(8388609)
            if len(data)>8388608 or hashlib.sha256(data).hexdigest()!=entry['file_sha256']:
                raise ValueError('Original checkpoint file size or hash changed')
            path=base/'inputs'/relative;path.parent.mkdir(parents=True,exist_ok=True)
            with path.open('xb') as stream:stream.write(data)
            downloads.append({'label':entry['label'],'url':url,'bytes':len(data),'sha256':entry['file_sha256'],'tls_verified':True,'attempts':1})
        write(base/'DOWNLOADS.json',downloads)
        command=[sys.executable,'-m','experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_partition_v3',
            '--checkpoint-manifest',str(checkpoint_manifest),'--source-manifest',str(manifest),'--source-sha256',SOURCE_SHA,
            '--output',str(base/'run'),'--phase',PHASE,'--index',str(INDEX),
            '--qualification',str(qualification),'--qualification-sha256',QUALIFICATION_SHA]
        if PHASE=='CAL':
            frozen=base/'admission/FROZEN_BEFORE_CAL.json'
            if sha(frozen)!=FROZEN_SHA:raise ValueError('Pre-CAL frozen TRAIN seal changed')
            command.extend(['--frozen',str(frozen),'--frozen-sha256',FROZEN_SHA])
        result_path=base/'run/RESULTS.json'
    write(base/'TASK_PLAN.json',{'phase':PHASE,'index':INDEX,'command':command,'source_manifest_sha256':SOURCE_SHA,
        'protocol_sha256':PROTOCOL_SHA,'payload_sha256':PAYLOAD_SHA,'qualification_sha256':QUALIFICATION_SHA,
        'frozen_before_CAL_sha256':FROZEN_SHA,'child_timeout_seconds':CHILD_TIMEOUT,'artifact_limit_bytes':134217728,
        'complete_source_block':PHASE!='qualification','failure_resampling':False})
    with (base/'STDOUT.txt').open('x') as stdout,(base/'STDERR.txt').open('x') as stderr:
        child=subprocess.run(command,cwd=source,env=environment,stdout=stdout,stderr=stderr,timeout=CHILD_TIMEOUT)
    if result_path.exists():result=json.loads(result_path.read_text())
    if child.returncode!=0:failure={'stage':'child','exit_code':child.returncode}
    for name,pin in files.items():
        if sha(source/name)!=pin:raise ValueError('Source changed during execution')
except BaseException as exc:
    failure={'stage':'outer_or_timeout','type':type(exc).__name__,'error':str(exc),'traceback':traceback.format_exc()}
success=failure is None and result is not None
if PHASE=='qualification':success=success and result.get('success') is True
receipt={'schema':'hepta.sampled-headroom.cloud-envelope.v3','phase':PHASE,'index':INDEX,
    'source_manifest_sha256':SOURCE_SHA,'protocol_sha256':PROTOCOL_SHA,'payload_sha256':PAYLOAD_SHA,
    'qualification_sha256':QUALIFICATION_SHA,'frozen_before_CAL_sha256':FROZEN_SHA,
    'child_exit_code':None if child is None else child.returncode,'failure':failure,'experiment_success':success,
    'result':result,'downloads':downloads,'python':sys.version,'platform':platform.platform(),
    'whole_process_cpu_seconds_before_archive':cpu()-started_cpu,'whole_process_wall_seconds_before_archive':time.perf_counter()-started,
    'complete_actual_and_partial_outputs_retained':True,'failed_population_removed':False,
    'cloud_process_restarts_equal_single_process_physical_cost_law':False}
write(base/'CLOUD_RUN.json',receipt)
file_map={str(p.relative_to(base)):sha(p) for p in sorted(base.rglob('*')) if p.is_file()}
write(base/'CLOUD_MANIFEST.json',{'files':file_map,'source_manifest_sha256':SOURCE_SHA,'retained_partial_outputs':True})
artifact=pathlib.Path.cwd()/'results.tar.gz'
with artifact.open('xb') as stream:
    with tarfile.open(fileobj=stream,mode='w:gz',compresslevel=6) as archive:archive.add(base,arcname=base.name)
print(json.dumps({'artifact':'results.tar.gz','bytes':artifact.stat().st_size,'sha256':sha(artifact),
    'experiment_success':success,'phase':PHASE,'index':INDEX,'failure':failure,
    'within_declared_artifact_limit':artifact.stat().st_size<=134217728,
    'whole_process_cpu_seconds_including_archive':cpu()-started_cpu,
    'whole_process_wall_seconds_including_archive':time.perf_counter()-started}),flush=True)
# Artifact delivery, process exit, test success and scientific completion are
# distinct. Failures retain their artifact and are never converted to successes.
'''


def build(source, checkpoint_manifest, output, *, phase, index=None, qualification=None, frozen=None):
    source, checkpoint_manifest, output = map(Path, (source, checkpoint_manifest, output))
    manifest = source / "FINAL_SOURCE_MANIFEST.json"
    raw = manifest.read_bytes(); source_sha = hashlib.sha256(raw).hexdigest()
    files = {"source/FINAL_SOURCE_MANIFEST.json": raw, "inputs/CHECKPOINTS.json": checkpoint_manifest.read_bytes()}
    if hashlib.sha256(files["inputs/CHECKPOINTS.json"]).hexdigest() != CHECKPOINT_SHA:
        raise ValueError("Exact original four-ancestor manifest required")
    for relative, pin in json.loads(raw)["files"].items():
        path = source / relative; content = path.read_bytes()
        if path.is_symlink() or hashlib.sha256(content).hexdigest() != pin:
            raise ValueError("Frozen source byte changed")
        files["source/" + relative] = content
    protocol_sha = hashlib.sha256(files["source/" + PREFIX + "/closure_v3/SAMPLED_INNOVATION_HEADROOM_PROTOCOL_V3.json"]).hexdigest()
    qualification_sha = frozen_sha = None
    if phase == "qualification":
        if index is not None or qualification is not None or frozen is not None:
            raise ValueError("Qualification cannot consume formal data or be a selected block")
    else:
        if phase not in {"TRAIN", "TRAIN_STATIC", "CAL"} or type(index) is not int or not 0 <= index < (4 if phase == "CAL" else 8):
            raise ValueError("A complete predeclared formal source block is required")
        content = Path(qualification).read_bytes(); receipt = json.loads(content)
        if (receipt.get("schema") != "hepta.sampled-headroom.partition-qualification.v3"
                or receipt.get("success") is not True or receipt.get("ran") != 15
                or receipt.get("source_manifest_sha256") != source_sha or receipt.get("protocol_sha256") != protocol_sha
                or any(receipt.get(key) != 0 for key in ("errors", "failures", "skipped"))):
            raise ValueError("All fifteen actual same-source cloud qualification tests must pass")
        files["admission/TEST_RESULT.json"] = content; qualification_sha = hashlib.sha256(content).hexdigest()
        if phase == "CAL":
            content = Path(frozen).read_bytes(); admission = json.loads(content)
            if (admission.get("source_manifest_sha256") != source_sha or admission.get("protocol_sha256") != protocol_sha
                    or admission.get("TRAIN_requests") != 10240 or admission.get("TRAIN_STATIC_requests") != 20992
                    or admission.get("CAL_request_count_at_freeze") != 0 or admission.get("CAL_data_constructed") is not False):
                raise ValueError("Complete frozen TRAIN admission must precede CAL packaging")
            files["admission/FROZEN_BEFORE_CAL.json"] = content; frozen_sha = hashlib.sha256(content).hexdigest()
        elif frozen is not None:
            raise ValueError("TRAIN entry cannot carry CAL admission")
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:xz", preset=6) as archive:
        for name, content in sorted(files.items()):
            info = tarfile.TarInfo(name); info.size = len(content); info.mode = 0o600; info.mtime = 0
            archive.addfile(info, io.BytesIO(content))
    payload = buffer.getvalue()
    values = {"PAYLOAD_B64": base64.b64encode(payload).decode(), "PAYLOAD_SHA": hashlib.sha256(payload).hexdigest(),
        "SOURCE_SHA": source_sha, "PROTOCOL_SHA": protocol_sha, "CHECKPOINT_SHA": CHECKPOINT_SHA, "PREFIX": PREFIX,
        "PHASE": phase, "INDEX": index, "QUALIFICATION_SHA": qualification_sha, "FROZEN_SHA": frozen_sha,
        "TASK_ID": "sampled-headroom-cloud-qualification-v3" if index is None else f"sampled-headroom-cloud-{phase.lower()}-{index:02d}-v3",
        "CHILD_TIMEOUT": 600 if phase == "qualification" else 3000}
    entry = ("\n".join(key + " = " + repr(value) for key, value in values.items()) + "\n" + BOOTSTRAP).encode()
    if len(entry) > 262144:
        raise ValueError("Complete source/admission entry exceeds the standard 262144-byte bound")
    output.mkdir(parents=True, exist_ok=False)
    (output / "entry.py").write_bytes(entry)
    receipt = {key: value for key, value in values.items() if key != "PAYLOAD_B64"}
    receipt.update(entry_bytes=len(entry), entry_sha256=hashlib.sha256(entry).hexdigest(), payload_bytes=len(payload))
    (output / "ENTRY.json").write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n")
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--checkpoints", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--phase", choices=("qualification", "TRAIN", "TRAIN_STATIC", "CAL"), required=True)
    parser.add_argument("--index", type=int)
    parser.add_argument("--qualification", type=Path)
    parser.add_argument("--frozen", type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.source, args.checkpoints, args.output, phase=args.phase,
                           index=args.index, qualification=args.qualification, frozen=args.frozen), sort_keys=True))


if __name__ == "__main__":
    main()
