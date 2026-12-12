"""Verify retained bytes and replay the complete fixed-graph all-cost proof."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tarfile
import time


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest-sha256');p.add_argument('--self-test',action='store_true')
    a=p.parse_args();require(not sys.flags.optimize,'normal Python execution required')
    start=time.monotonic();root=Path(__file__).resolve().parent
    raw=(root/'MANIFEST.json').read_bytes()
    if a.manifest_sha256:
        require(hashlib.sha256(raw).hexdigest()==a.manifest_sha256,'external manifest pin')
    manifest=json.loads(raw)
    require(manifest['schema']=='hepta-b49-partition-qualification-v1','manifest schema')
    members=0
    for name,expected in manifest['files'].items():
        path=PurePosixPath(name)
        require(len(path.parts)==1 and not path.is_absolute(),'flat safe artifact name')
        require(identity((root/name).read_bytes())==expected,'artifact identity: '+name)
        require(expected['bytes']<=512000,'repository per-blob delivery limit')
    for name,expected_members in manifest['archive_members'].items():
        with tarfile.open(root/name,'r:*') as archive:
            actual={}
            for item in archive.getmembers():
                require(item.isfile(),'regular capsule member')
                path=PurePosixPath(item.name)
                require(not path.is_absolute() and '..' not in path.parts and item.name not in actual,'safe unique capsule member')
                stream=archive.extractfile(item);require(stream is not None,'readable capsule member')
                actual[item.name]=identity(stream.read());members+=1
            require(actual==expected_members,'complete unchanged capsule contents: '+name)
    endpoint=json.loads((root/'ENDPOINT_RESULT.json').read_bytes())
    require(endpoint['status']=='COMPLETE' and endpoint['native_calls_attempted']==8 and endpoint['native_calls_validated']==8,'eight complete endpoints')
    require(endpoint['baseline_sha256']=='608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937','actual trained baseline')
    require(len(endpoint['arms'])==4 and all(len(arm['calls'])==2 for arm in endpoint['arms']),'complete four-arm two-law matrix')
    for arm in endpoint['arms']:
        for call in arm['calls']:
            require(call['status']=='VALIDATED' and call['target_mismatches']==0 and call['all_context_noninferiority'],'endpoint status and action target')
            require(sum(w['native_states'] for w in call['worlds'])==792,'complete state count')
            require(sum(w['ndu']['contexts'] for w in call['worlds'])==5219,'complete context count')
    command=[sys.executable,str(root/'verify_all_cost.py'),'--certificate',str(root/'ALL_COST_CERTIFICATE.json.gz'),
             '--sha256','4148a801b5796216ca0d38ab038981e88740426fbe111e97e0bdab91f4f869d1']
    if a.self_test:command.append('--self-test')
    done=subprocess.run(command,capture_output=True,text=True,timeout=60)
    require(done.returncode==0,'frozen all-cost checker failed: '+done.stderr)
    proof=json.loads(done.stdout)
    require(proof['status']=='PASS' and proof['candidates']==4 and proof['laws']==2 and proof['states_per_candidate']==792,'full proof coverage')
    if a.self_test:require(proof['corruption_controls']==4,'four corruption controls')
    for name,expected in manifest['files'].items():
        require(identity((root/name).read_bytes())==expected,'input bytes unchanged: '+name)
    print(json.dumps({'status':'PASS','payloads':len(manifest['files']),'archive_members':members,
        'manifest_sha256':hashlib.sha256(raw).hexdigest(),'all_cost_proof':proof,
        'scope':'payload integrity plus unchanged portable fixed-graph proof; owner-input-dependent fit/native/dual algorithms not reexecuted',
        'native_calls':0,'optimizer_calls':0,'new_worlds':0,'wall_seconds':time.monotonic()-start},sort_keys=True))


if __name__=='__main__':
    main()
