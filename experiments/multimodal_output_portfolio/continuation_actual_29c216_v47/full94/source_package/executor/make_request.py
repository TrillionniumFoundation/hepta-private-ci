"""Bounded full94 prepare/finalize metadata only. No candidate, target or H call."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import resource
import signal
import sys
import time
sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'source'))
import ascii94_contract as R
import ascii94_sources as S
from ascii94_normal import request
FLAGS=('source_review_passed','both_actual_F_normals_archives_and_originals_admitted',
       'actual_provider_source_and_environment_admitted','new_current_environment_resources_admitted',
       'actual_native_worker_compatibility_admitted','old_exposed_three_exports_after_new_full94_authorized',
       'same_key_attempts_reconciled')


def encoded(v): return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode('ascii')

def sync(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)

def write(path,raw):
    if len(raw)>R.META_CAP:raise ValueError('Bounded complete metadata')
    with path.open('xb') as f:
        os.chmod(path,0o600);f.write(raw);f.flush();os.fsync(f.fileno())
    sync(path.parent)
    if S.read(path)!=raw:raise ValueError('Whole metadata readback')
    return {'path':str(path),**S.pin(raw)}

def identity(binding):
    raw=json.dumps({k:v for k,v in binding.items() if k!='root_review'},
                   sort_keys=True,separators=(',',':'),allow_nan=False).encode('ascii')
    return hashlib.sha256(raw).hexdigest()


def prepare(spec):
    required={'schema','source_root','source_manifest_sha256','parent_root','parent_point_binding',
              'current_environment','execution','science_output'}
    if type(spec) is not dict or set(spec)!=required or spec['schema']!='ndu.ascii94.metadata-input.v1':
        raise ValueError('Exact new full94 metadata fields')
    own=S.inventory(spec['source_root'],spec['source_manifest_sha256'])
    parent_source=S.inventory(spec['parent_root'],R.PARENT_RETENTION_SOURCE)
    point_raw=S.descriptor(spec['parent_point_binding']);point=S.parse(point_raw)
    env_raw=S.descriptor(spec['current_environment']);env=S.parse(env_raw)
    if (point.get('schema')!='ndu.encoder-GC.actual-binding.v1'
        or point.get('source_manifest_sha256')!=R.SAME_POINT_SOURCE
        or point.get('projection_source_manifest_sha256')!=R.PROVIDER_SOURCE
        or env.get('schema')!='ndu.encoder-GC.current-environment.v1'):
        raise ValueError('Original actual input pair/F words plus independently current environment')
    value={k:point[k] for k in ('projection_root','projection_source_manifest_sha256',
        'observed','checkpoint','forwards','target_exports','native_binding','native_binary','native_compatibility')}
    value.update(schema='ndu.ascii94.actual-binding.v1',profile=R.PROFILE,
        source_manifest_sha256=spec['source_manifest_sha256'],normal_key=R.KEY,
        output_root=spec['science_output'],resources=R.resources(),parent_root=spec['parent_root'],
        current_environment=spec['current_environment'],root_review=None,terminal_semantics=R.SEMANTICS,
        parent_point_binding=spec['parent_point_binding'],execution=spec['execution'])
    request(spec['source_root'],spec['source_manifest_sha256'],
            {'path':'/NOT_AN_ACTUAL_BINDING','bytes':0,'sha256':'0'*64},value)
    return value,{'own':own,'parent':parent_source},point_raw,env_raw


def main():
    entry=time.monotonic();deadline=entry+120
    def stop(*unused):os._exit(124)
    signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop)
    signal.setitimer(signal.ITIMER_REAL,max(.000001,deadline-time.monotonic()))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_CPU,(100,110))
    resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
    parser=argparse.ArgumentParser()
    parser.add_argument('--mode',choices=('prepare','finalize'),required=True)
    for name in ('spec','spec-sha','output'):parser.add_argument('--'+name,required=True)
    parser.add_argument('--review');parser.add_argument('--review-sha')
    a=parser.parse_args();raw=S.read(Path(a.spec))
    if S.pin(raw)['sha256']!=a.spec_sha:raise ValueError('Exact complete metadata spec')
    spec=S.parse(raw);out=Path(a.output)
    if not out.is_absolute() or out.resolve()!=out:raise ValueError('Canonical new metadata output')
    out.mkdir(mode=0o700,parents=False,exist_ok=False);sync(out);sync(out.parent)
    write(out/'SPEC.original.json',raw)
    value,sources,point,environment=prepare(spec)
    write(out/'PARENT_POINT_BINDING.original.json',point)
    write(out/'CURRENT_ENVIRONMENT.original.json',environment)
    write(out/'DRAFT_BINDING.json',encoded(value))
    template=dict(schema='ndu.ascii94.root-review.v1',source_manifest_sha256=spec['source_manifest_sha256'],
        input_identity=identity(value),global_first_run_assertion=None,new_targets_authorized=False,
        evidence=[],**{k:None for k in FLAGS})
    write(out/'ROOT_REVIEW.template.json',encoded(template))
    if a.mode=='finalize':
        if a.review is None or a.review_sha is None:raise ValueError('Actual independent root review required')
        body=S.read(Path(a.review))
        if S.pin(body)['sha256']!=a.review_sha:raise ValueError('Whole root review SHA')
        review=S.parse(body)
        if (any(review.get(k)!=template[k] for k in ('schema','source_manifest_sha256','input_identity',
                                                    'global_first_run_assertion','new_targets_authorized'))
            or any(review.get(k) is not True for k in FLAGS)
            or type(review.get('evidence')) is not list or not 8<=len(review['evidence'])<=64
            or sum(x['bytes'] for x in review['evidence'])>16<<20):
            raise ValueError('No templates, invented first-run assertion, or unsupported approval')
        for item in review['evidence']:S.descriptor(item)
        value['root_review']={'path':a.review,**S.pin(body)}
        write(out/'ROOT_REVIEW.original.json',body)
        binding=write(out/'ROOT_BINDING.json',encoded(value))
        write(out/'NORMAL_REQUEST.json',encoded(request(spec['source_root'],spec['source_manifest_sha256'],binding,value)))
    write(out/'RESULT.json',encoded({'passed':True,'mode':a.mode,'source':sources,
        'input_identity':identity(value),'normal_request_created':a.mode=='finalize',
        'normal_started':False,'target_body_or_candidate_calls':0,'global_first_run_assertion':None}))
    if time.monotonic()>=deadline:stop()
    print(json.dumps({'passed':True,'metadata_only':True,'mode':a.mode,'output':str(out)}),flush=True)
    if time.monotonic()>=deadline:stop()
    os._exit(0)


if __name__=='__main__':main()
