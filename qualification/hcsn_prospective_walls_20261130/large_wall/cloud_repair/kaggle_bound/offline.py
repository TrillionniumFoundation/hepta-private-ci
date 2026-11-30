"""Exercise the actual installed router and state machine against a local synthetic Kaggle transport."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import route
NATIVE_HASH='5d509f9dff6498aadae56527752f70aeede62388f67b5e43605ede88c5fb85ef'

class Provider:
    def __init__(self,root,base):
        self.root=root;self.base=base;self.sent=[];self.replies={};self.complete=False;self.wrong=False;self.ambiguous=False
    def call(self,provider,account,args,timeout=90):
        assert provider=='kaggle';verb=args[1];opt=lambda n:args[args.index(n)+1]
        identity={'authenticated':True,'username':account}
        if verb=='account':return identity
        if verb=='quota':return {'account':identity,'raw_quota':{'gpuQuota':{'totalTimeAllowed':'108000s','timeUsed':'0s','timeReserved':'0s'}}}
        if verb=='readiness':return {'ready':True,'inventory_verified':True,'creation_protocol':'SaveKernel.targetless-new-title.v1'}
        if verb=='submit':
            key=opt('--request-id');self.sent.append((key,list(args)))
            intent={'source_sha256':route.sha(Path(opt('--source')).read_bytes()),'timeout_seconds':int(opt('--timeout')),'accelerator':opt('--accelerator'),
                    'internet':False,'kernel_type':'script','language':'python','is_private':True,'dataset_sources':([opt('--dataset-source')] if '--dataset-source' in args else []),
                    'kernel_sources':[],'model_sources':[],'competition_sources':[],
                    'docker_image':route.GPU_IMAGE,'docker_image_pinning_type':'original'}
            if self.wrong:intent['dataset_sources']=[]
            self.replies[key]={'request_id':key,'intent':intent,'input_digest':route.sha(route.canon(intent)),'submission_state':'ACCEPTED','remote_submission_state':'SENT',
                'identity_verified':True,'remote_effect_unknown':False,'notebook_ref':account+'/offline-model','notebook_version':1,'kernel_id':44,'kernel_session_id':55}
            if self.ambiguous:raise self.base.RouterError('SIMULATED_RESPONSE_LOST')
            return dict(self.replies[key],remote_state='RUNNING')
        if verb in ('resume','status'):return dict(self.replies[opt('--request-id')],remote_state='COMPLETE' if self.complete else 'RUNNING')
        if verb=='logs':return {'snapshot_bytes':3,'text':'ok\n','next_cursor':'1:3','eof':True,'snapshot_sha256':route.sha(b'ok\n')}
        if verb=='artifacts':
            root=self.root/'provider-files';root.mkdir(exist_ok=True);blob=b'\x00\xff\x00true binary artifact\x00';(root/'weights.bin').write_bytes(blob)
            return {'directory':str(root),'remote_manifest_verified':True,'remote_manifest_name':'hepta-execution-manifest.json',
                    'files':[{'path':'weights.bin','bytes':len(blob),'sha256':route.sha(blob)}]}
        raise AssertionError(args)

def want_error(fn,word):
    try:fn()
    except Exception as err:
        assert word in str(err),(word,repr(err));return str(err)
    raise AssertionError('expected rejection '+word)

def main(release):
    sys.path.insert(0,str(release.resolve()));import hepta_compute_adoption as official
    anchor=json.loads((release/'runtime-files.json').read_bytes());assert route.sha((release/'runtime-files.json').read_bytes())=='e78c3ebd33ca2068d90da4edf70f2fc6b40154c4e8dfd74eb09f93204c8fe88c'
    for name in ('hepta_compute_base.py','hepta_compute_adoption.py','adoption_controller.py','adoption_security.py'):
        assert route.sha((release/name).read_bytes())==anchor['files'][name]
    native_file=release/'native/kaggle_jobs.py'
    if not native_file.is_file():native_file=Path('/home/qian-qi/.local/share/hepta-kaggle/releases/batch-0.1.14-reservation-retirement-6462/kaggle_jobs.py')
    assert route.sha(native_file.read_bytes())==NATIVE_HASH
    out={};user=b'print("A finite training fixture")\n';payload=route.wrap(user);h=route.sha(payload);e=official.base.RouterError
    meta=route.verify_body(payload,h);out['canonical_binding']=meta
    out['changed_source']=want_error(lambda:route.verify_body(payload+b'\n',h),'WORKLOAD_SOURCE_HASH_MISMATCH')
    broken=payload.replace(b'_hdigest.update',b'pass #_hdigest.update');out['even_new_hash_cannot_skip_precheck']=want_error(lambda:route.verify_body(broken,route.sha(broken)),'SOURCE_PREFLIGHT_CHANGED')
    for mode in ('normal','lost','bad'):
        with tempfile.TemporaryDirectory() as td:
            home=Path(td);cfg=home/'.config/hepta-kaggle';cfg.mkdir(parents=True);(cfg/'accounts.json').write_text(json.dumps({'default_account':'lab','accounts':{'lab':{},'lab2':{}}}))
            src=home/'source.py';src.write_bytes(payload);c=SimpleNamespace(layout=SimpleNamespace(home=home));native=Provider(home,official.base)
            cls=route.make_router(official.Router,e,h,'lab');router=cls(launcher=native,_coordinator=c);stock=official.Router(launcher=native,_coordinator=c)
            opts=dict(provider='kaggle',account='lab',accelerator='T4',wall_seconds=36000,artifacts=['weights.bin'])
            if mode=='normal':
                with stock.store.account_lock('kaggle','lab',timeout=0):
                    # launch a different process, rather than testing a Python lock held by the same object.
                    cmd=[sys.executable,'-c',"from pathlib import Path;import sys;sys.path.insert(0,sys.argv[1]);import hepta_compute_base as b;s=b.Store(Path(sys.argv[2]));\ntry:\n with s.account_lock('kaggle','lab',timeout=0):print('unexpected')\nexcept b.RouterError as e:print(e.code)\nwith s.account_lock('kaggle','lab2',timeout=0):print('other_account_usable')",str(release),str(router.store.root)]
                    lines=subprocess.check_output(cmd,text=True).splitlines();assert lines==['ACCOUNT_OR_REQUEST_BUSY','other_account_usable'];out['cross_process_formal_locks']=lines
                    assert 'ACCOUNT_OR_REQUEST_BUSY' in router.probe('kaggle','lab','T4',36000,'check')['blockers']
                out['wrong_account']=want_error(lambda:router.plan(route.REQUEST,src,**dict(opts,account='lab2')),'WIKITEXT_PLAN_SCOPE_CHANGED')
                out['wrong_request']=want_error(lambda:router.execute('different-key'),'WIKITEXT_WRONG_REQUEST')
            plan=router.plan(route.REQUEST,src,**opts);pk=plan['provider_request_id'];assert not native.sent
            assert router.plan(route.REQUEST,src,**opts)['digest']==plan['digest']
            if mode=='normal':
                out['changed_timeout_same_key']=want_error(lambda:router.plan(route.REQUEST,src,**dict(opts,wall_seconds=35999)),'REQUEST_INTENT_CONFLICT')
                # Two successive historical planned records can exist, as documented by the live-capacity router.
                another=stock.plan('independent-stock-fixture',src,**opts);out['same_account_distinct_request_plans']=[plan['state'],another['state']]
                assert stock.inspect(route.REQUEST)['digest']==plan['digest'];assert not native.sent
            native.wrong=mode=='bad';native.ambiguous=mode=='lost';first=router.execute(route.REQUEST);second=router.execute(route.REQUEST)
            assert len(native.sent)==1;assert native.sent[0][0]==pk
            if mode=='bad':
                assert first['state']=='RECONCILIATION_REQUIRED' and second['state']=='RECONCILIATION_REQUIRED';out['wrong_native_attachment']=first['state'];continue
            assert first['state']==second['state']=='RUNNING';native.complete=True
            row=stock.inspect(route.REQUEST);assert row['state']=='REMOTE_TERMINAL'
            done=stock.collect(route.REQUEST,max_bytes=65536);assert done['state']=='COLLECTED' and not done['outputs']['missing_expected_artifacts']
            file=done['outputs']['files'][0];assert route.sha(Path(file['path']).read_bytes())==file['sha256']
            if mode=='normal':
                out['official_collection']={'state':done['state'],'binary_sha':file['sha256'],'bytes':file['bytes'],'native_input_digest':native.replies[pk]['input_digest'],
                    'source_sha':h,'execution_source_sha':done['execution_source']['sha256'],'submission_count':len(native.sent)}
            else:out['lost_response_recovery']={'provider_submissions':len(native.sent),'final':done['state']}
    return out
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--release',type=Path,required=True);a=p.parse_args();print(json.dumps(main(a.release),indent=2))
