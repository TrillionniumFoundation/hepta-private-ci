"""One WikiText dataset attachment using the installed router's original plan, locks and collection."""
from __future__ import annotations
import argparse
import base64
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys

REQUEST='hcsn-037661-kaggle-long-wall-3seed-v1'
DATASET='rohitgr/wikitext'
GPU_IMAGE='gcr.io/kaggle-gpu-images/python@sha256:de153e6d303881930c51286216393d56f56b26458d0661350305a1e8144eea01'
GATE='# hepta-wikitext-input-v1 '
PARTS={'train':'57f3eb280cfe78d8cebe3aa76d7416607845416e22464dd9709ccb487f8d7b92',
       'valid':'fbf387067edf87fc0f11e8cc1708be8ff6c944f6eeb98c1e34140c8a95629a00',
       'test':'7952b062817620ac99b47296dc945942b55068d0e85baf1f95f300c7ad1480ef'}
BINDING={'dataset':DATASET,'reference_version':1,'canonical_utf8_sha256':PARTS}
BOOT_SHA='dd23103eba4ba8ba75c0f2123d0b2063ad84d42dc255832cded2a652544ac8dd'
RELEASE=Path('/home/qian-qi/.hepta-kaggle-adoption-releases/v9-live-capacity-6545')
ENVIRONMENT=Path('/home/qian-qi/.hepta-kaggle-adoption-releases/sdk-20261109-v1/venv')

def canon(value):return json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()
def sha(value):return hashlib.sha256(value).hexdigest()

# This guard is prepended to the user's frozen program, before any import of a training framework.
PREFLIGHT='''import base64 as _hb64, hashlib as _hh, os as _ho
from pathlib import Path as _HP
_hdirs=[p.parent for p in _HP('/kaggle/input').rglob('wiki.train.raw') if p.parent.name=='wikitext-2-raw']
_hdirs=sorted(set(p.resolve() for p in _hdirs))
if len(_hdirs)!=1: raise RuntimeError('WIKITEXT_AUTHORIZED_MOUNT_AMBIGUOUS_OR_MISSING')
_hd=_hdirs[0]
for _hpart,_hexpect in _hparts.items():
    _hfile=_hd/('wiki.'+_hpart+'.raw')
    _hdigest=_hh.sha256()
    with _hfile.open('rb') as _hs:
        for _hline in _hs:
            _hdigest.update(_hline if _hline.strip() else b'\\n')
    if _hdigest.hexdigest()!=_hexpect: raise RuntimeError('WIKITEXT_CONTENT_HASH_MISMATCH_'+_hpart)
_ho.environ['HEPTA_WIKITEXT_RAW_DIR']=str(_hd)
'''

def wrap(user):
    user.decode('utf-8');seal={**BINDING,'request_id':REQUEST,'user_source_sha256':sha(user)}
    return (GATE+canon(seal).decode()+'\n_hparts='+repr(PARTS)+'\n'+PREFLIGHT+
            'exec(compile(_hb64.b64decode('+repr(base64.b64encode(user).decode())+", validate=True), __file__, 'exec'), globals())\n").encode()

def verify_body(source,expected):
    if sha(source)!=expected:raise ValueError('WORKLOAD_SOURCE_HASH_MISMATCH')
    head=source.split(b'\n',1)[0].decode()
    if not head.startswith(GATE):raise ValueError('DATASET_BINDING_MISSING')
    meta=json.loads(head[len(GATE):]);user_sha=meta.get('user_source_sha256','')
    if len(user_sha)!=64 or meta!={**BINDING,'request_id':REQUEST,'user_source_sha256':user_sha}:raise ValueError('DATASET_BINDING_CHANGED')
    import ast
    try: user=base64.b64decode(ast.parse(source).body[-1].value.args[0].args[0].args[0].value,validate=True)
    except (AttributeError,ValueError,IndexError,TypeError,SyntaxError) as exc:raise ValueError('UNRECOGNIZED_GUARDED_SOURCE') from exc
    if sha(user)!=user_sha or wrap(user)!=source:raise ValueError('SOURCE_PREFLIGHT_CHANGED')
    return meta

def native_intent(record):
    return {'source_sha256':record['execution_source']['sha256'],'timeout_seconds':record['intent']['timeout'],
            'accelerator':'NvidiaTeslaT4','internet':False,'kernel_type':'script','language':'python','is_private':True,
            'dataset_sources':[DATASET],'kernel_sources':[],'model_sources':[],'competition_sources':[],
            'docker_image':GPU_IMAGE,'docker_image_pinning_type':'original'}

def make_router(stock,router_error,expected,account):
    class WikiRouter(stock):
        def plan(self,request_id,source,**options):
            if (request_id!=REQUEST or options.get('provider')!='kaggle' or options.get('account')!=account or options.get('accelerator')!='T4'):
                raise router_error('WIKITEXT_PLAN_SCOPE_CHANGED')
            try:verify_body(Path(source).read_bytes(),expected)
            except ValueError as e:raise router_error(str(e)) from e
            result=super().plan(request_id,source,**options);self.validate_owned(result);return result
        def execute(self,request_id):
            if request_id!=REQUEST:raise router_error('WIKITEXT_WRONG_REQUEST')
            self.validate_owned(self.store.get(request_id));return super().execute(request_id)
        def validate_owned(self,record):
            i=record['intent'];pk='hc-'+sha(REQUEST.encode())[:40]
            if (record['request_id']!=REQUEST or record.get('adoption') or record['provider_request_id']!=pk or
                record['provider']!='kaggle' or record['account']!=account or i['source_sha256']!=expected or
                i['accelerator']!='T4' or i['requested_account']!=account or i['requested_provider']!='kaggle' or
                i['kaggle_private'] is not True or i['kaggle_internet'] is not False or sha(canon(i))!=record['digest']):
                raise router_error('WIKITEXT_FROZEN_BINDING_CONFLICT')
            try:verify_body(Path(record['source']).read_bytes(),expected)
            except ValueError as e:raise router_error(str(e)) from e
        def call(self,record,args,timeout=90):
            self.validate_owned(record)
            verb=args[1] if len(args)>1 and args[0]=='batch' else None
            if verb=='submit':
                path=record['execution_source']['path']
                expected_args=['batch','submit','--request-id',record['provider_request_id'],'--source',path,
                               '--timeout',str(record['intent']['timeout']),'--accelerator','NvidiaTeslaT4']
                if list(args)!=expected_args:raise router_error('WIKITEXT_NATIVE_ARGUMENTS_CHANGED')
                args=[*args,'--dataset-source',DATASET]
            result=super().call(record,args,timeout=timeout)
            if verb in ('submit','status','resume'):
                target=native_intent(record)
                if (result.get('request_id')!=record['provider_request_id'] or result.get('intent')!=target or
                    result.get('input_digest')!=sha(canon(target))):raise router_error('WIKITEXT_NATIVE_INPUT_DIGEST_MISMATCH')
            return result
    return WikiRouter

def load_official():
    # Independently verify the same immutable release and module hashes as the installed launcher.
    if sys.prefix!=str(ENVIRONMENT) or not sys.flags.isolated or not sys.dont_write_bytecode or Path.home()!=Path('/home/qian-qi'):
        raise RuntimeError('APPROVED_ROG_ISOLATED_INTERPRETER_REQUIRED')
    bootstrap=RELEASE/'bootstrap_fixed.py'
    if bootstrap.resolve()!=bootstrap or sha(bootstrap.read_bytes())!=BOOT_SHA:raise RuntimeError('RELEASE_BOOTSTRAP_CHANGED')
    spec=importlib.util.spec_from_file_location('checked_hepta_release',bootstrap);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    raw_manifest=m.checked_file(RELEASE/'runtime-files.json',limit=65536)
    if sha(raw_manifest)!='e78c3ebd33ca2068d90da4edf70f2fc6b40154c4e8dfd74eb09f93204c8fe88c':raise RuntimeError('UNEXPECTED_FIXED_RELEASE')
    manifest=json.loads(raw_manifest)
    if manifest.get('schema')!='hepta-kaggle-adoption-runtime-files-v1':raise RuntimeError('INVALID_BASE_RELEASE_MANIFEST')
    if sha(m.checked_file(RELEASE/'hepta_compute_base.py'))!='b689d8888c2eea536d8aa28a5c5bac86869f4dfed4c1996121cdb607ac9f47e8':raise RuntimeError('UNEXPECTED_BASE_ROUTER')
    # Match a fixed manifest footprint, including the registered adoption route, without invoking it.
    names={'adoption_security.py','adoption_controller.py','kaggle_adoption_target.py','kaggle_bound_target.py','kaggle_jobs.py','kaggle_transport.py','hepta_compute_base.py','hepta_compute_adoption.py','hepta_kaggle_adoption.py','mac_sign_adoption.py','cpu08_registered_target.json','register_mac_authority.py','trusted/account_launcher.py','hepta_compute_batch.py','reservation_retirement.py'}
    if set(manifest['files'])!=names:raise RuntimeError('UNEXPECTED_RELEASE_CONTENTS')
    for name,h in manifest['files'].items():
        if sha(m.checked_file(RELEASE/name))!=h:raise RuntimeError('RELEASE_HASH_MISMATCH')
    sys.path.insert(0,str(RELEASE));import hepta_compute_adoption as official
    return official.Router,official.base.RouterError

def main():
    p=argparse.ArgumentParser();p.add_argument('verb',choices=['prepare','check-runtime','plan','execute','inspect','collect'])
    p.add_argument('--source',type=Path);p.add_argument('--output',type=Path);p.add_argument('--account');p.add_argument('--source-sha');p.add_argument('--timeout',type=int);p.add_argument('--artifact',action='append',default=[]);p.add_argument('--max-bytes',type=int,default=64*1024**2);a=p.parse_args()
    if a.verb=='prepare':
        blob=wrap(a.source.read_bytes());verify_body(blob,sha(blob))
        with a.output.open('xb') as f:f.write(blob)
        print(sha(blob));return
    if a.verb=='check-runtime':
        stock,error=load_official()
        print(json.dumps({'verified_release':str(RELEASE),'verified_manifest_sha256':'e78c3ebd33ca2068d90da4edf70f2fc6b40154c4e8dfd74eb09f93204c8fe88c','stock_router':stock.__module__+'.'+stock.__name__,'created_plan':False}));return
    if not a.account or not a.source_sha or len(a.source_sha)!=64:raise ValueError('FROZEN_ACCOUNT_AND_SOURCE_HASH_REQUIRED')
    stock,error=load_official();r=make_router(stock,error,a.source_sha,a.account)()
    if a.verb=='plan':
        verify_body(a.source.read_bytes(),a.source_sha)
        result=r.plan(REQUEST,a.source,provider='kaggle',account=a.account,accelerator='T4',wall_seconds=a.timeout,artifacts=a.artifact)
    else:
        row=r.store.get(REQUEST);r.validate_owned(row)
        result=r.collect(REQUEST,max_bytes=a.max_bytes) if a.verb=='collect' else getattr(r,a.verb)(REQUEST)
    r.validate_owned(result)
    print(json.dumps({'ok':True,'result':result},sort_keys=True))
if __name__=='__main__':main()
