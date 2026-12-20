"""Bounded saved-data collection after one normal scientific GHA service.
No model, archived source, codec, optimizer or scientific receiver is imported.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

TASK=Path('/tmp/hepta-audio-exact-realization-v1')
LOG_LIMIT=2 << 20
LOG_BYTES=0
CARRIER_CAPS={'runner.py':98304,'INPUT.json':65536,'PREPARATION.json':1048576,'installation.json':65536,
              'venv.log':2097152,'install.log':2097152,'pip_check.log':2097152,'versions.json':2097152,
              'science.stdout':4194304,'science.stderr':4194304,'SERVICE_STATUS.txt':64,
              'UNIT_PROPERTIES.txt':65536,'CI_COLLECTION.json':1048576}


def need(value,message):
    if not value:raise ValueError(message)


def sha(body):return hashlib.sha256(body).hexdigest()


def enc(value):return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def stamp(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_nlink)


def read(path,cap):
    for p in [path]+list(path.parents):need(not p.is_symlink(),'no artifact symlink')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as stream:
        a=os.fstat(stream.fileno());need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size<=cap,'bounded regular artifact')
        b=stream.read(cap+1);c=os.fstat(stream.fileno())
    need(stamp(a)==stamp(c)==stamp(path.lstat()) and len(b)==a.st_size,'stable full artifact read')
    return b


def emit(value):
    global LOG_BYTES
    raw=enc(value);need(LOG_BYTES+len(raw)<=LOG_LIMIT,'fixed2MiB original-byte log budget')
    sys.stdout.write(raw.decode());sys.stdout.flush();LOG_BYTES+=len(raw)


def log_original(name,body):
    emit({'schema':'HEPTA_EXACT_F32_ORIGINAL_BEGIN.v1','name':name,'bytes':len(body),'sha256':sha(body),'chunk_bytes':8192})
    for offset in range(0,len(body),8192):
        chunk=body[offset:offset+8192]
        emit({'schema':'HEPTA_EXACT_F32_ORIGINAL_CHUNK.v1','name':name,'offset':offset,'bytes':len(chunk),
              'sha256':sha(chunk),'base64':base64.b64encode(chunk).decode()})
    emit({'schema':'HEPTA_EXACT_F32_ORIGINAL_END.v1','name':name,'bytes':len(body),'sha256':sha(body),'complete':True})


def main():
    p=argparse.ArgumentParser();p.add_argument('--service-status',required=True,type=int);args=p.parse_args()
    report={'schema':'hepta.shared-audio-exact-ci-collection.v1','complete':False,
            'scientific_service_exit_code':args.service_status,'scientific_queries_performed_here':0,
            'source_or_model_imports':False,'log_full_media_claimed':False,'files':{}}
    success=False
    try:
        original=read(TASK/'INPUT.json',65536);spec=json.loads(original)
        caps=spec['output_caps'];need(len(caps)==87 and sum(caps.values())==77898596,'frozen87 schedule')
        root=TASK/'run_01';actual={}
        if root.is_dir():
            for base,dirs,files in os.walk(root,followlinks=False):
                for d in dirs:need(not (Path(base)/d).is_symlink(),'no directory symlink')
                for f in files:
                    path=Path(base)/f;name=path.relative_to(root).as_posix()
                    need(name in caps,'no unadmitted output name')
                    body=read(path,caps[name]);actual[name]={'bytes':len(body),'sha256':sha(body)}
        report['files']=actual
        carrier={}
        for name,cap in CARRIER_CAPS.items():
            if name!='CI_COLLECTION.json' and (TASK/name).exists():
                body=read(TASK/name,cap);carrier[name]={'bytes':len(body),'sha256':sha(body)}
        report['carrier_originals']=carrier
        need(sum(v['bytes'] for v in actual.values())+sum(v['bytes'] for v in carrier.values())+(1 << 20)<96 << 20,
             'whole normal artifact raw bytes including final collection reserve')
        if 'ARTIFACT_MANIFEST.json' in actual:
            manifest=json.loads(read(root/'ARTIFACT_MANIFEST.json',131072))
            need(manifest['manifest_excludes_itself'] is True,'manifest excludes itself')
            expected={x['name']:{'bytes':x['bytes'],'sha256':x['sha256']} for x in manifest['files']}
            need(len(expected)==len(manifest['files']) and expected=={k:v for k,v in actual.items() if k!='ARTIFACT_MANIFEST.json'},
                 'complete saved prefix manifest matches every output byte')
            report['prefix_manifest_verified']=True
        else:report['prefix_manifest_verified']=False
        if args.service_status==0:
            need(set(actual)==set(caps),'all87 expected originals')
            verification=json.loads(read(root/'verification.json',262144))
            decision=json.loads(read(root/'decision.json',65536))
            receipt=json.loads(read(root/'process_receipt.json',131072))
            need(verification['complete'] is True and verification['program_exit_code']==0
                 and receipt['complete'] is True and receipt['program_exit_code']==0
                 and manifest['complete'] is True and len(manifest['files'])==86
                 and verification['committed']==decision['committed']==receipt['committed'],
                 'saved success conditions agree with successful service exit')
            report.update(complete=True,committed=decision['committed'],decision=decision['decision']);success=True
        for name in ('baseline_admission.json','inverse_queries.json','decision.json','verification.json','process_receipt.json','runtime_resources.json'):
            if name in actual:log_original(name,read(root/name,caps[name]))
    except BaseException as exc:
        report.update(complete=False,error_type=type(exc).__name__,error=str(exc)[:2048]);success=False
    finally:
        report['log_bytes_before_report']=LOG_BYTES
        report['normal_artifact_still_contains_original_prefix']=True
        body=enc(report);need(len(body)<=1 << 20,'bounded collection receipt')
        TASK.mkdir(parents=True,exist_ok=True)
        with (TASK/'CI_COLLECTION.json').open('xb') as stream:stream.write(body)
        print(json.dumps({'schema':report['schema'],'complete':report['complete'],'files':len(report['files']),
                          'collection_sha256':sha(body),'service_status':args.service_status},sort_keys=True))
    raise SystemExit(0 if success else 1)


if __name__=='__main__':main()
