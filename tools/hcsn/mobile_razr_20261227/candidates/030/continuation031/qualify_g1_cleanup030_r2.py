from pathlib import Path
import copy,hashlib,importlib.util,json,types,ast
root=Path(__file__).resolve().parent
entry=root/'g1_cleanup030_observer.py'
assert len(entry.read_bytes())==10729 and hashlib.sha256(entry.read_bytes()).hexdigest()=='94c618b835bd08bc9088111efb54d020469358a43584066e0079a5c2578c31a7'
spec=importlib.util.spec_from_file_location('qualified_g1_cleanup',entry);g=importlib.util.module_from_spec(spec);spec.loader.exec_module(g)
s,d=g.fixture();old=g.load(False);new=g.load(True);checks=[]
def ok(name,yes):
 assert yes,name
 checks.append({'name':name,'passed':True})
def refused(name,call):
 try:r=call()
 except (RuntimeError,KeyError,ValueError,AssertionError)as e:checks.append({'name':name,'passed':True,'expected_refusal':str(e)});return
 assert type(r)is dict and r.get('cleanup_known')is not True,name+' unexpectedly accepted'
 checks.append({'name':name,'passed':True,'expected_refusal':'cleanup remains unverified'})
retained=json.loads((root/'READONLY-RESULT.json').read_bytes())
ok('retained actual G1 original refusal links exact driver and captured state',retained['original_refusal_reproduced']=='RuntimeError: GeneralApp retired-owner permission original interval differs' and retained['driver']['sha256']==g.DRIVER_SHA and retained['state']['sha256']==g.STATE_SHA)
result=g.offline(new)
ok('all unchanged original owner handoff absence consumers accept actual G1 after exact product correction',
 result['original_status']['phase']=='recovered' and result['original_status']['cleanup_known']is True
 and result['original_status']['goal_verified']is False and result['original_status']['error']=='后台响应提前结束')
functions=[n.name for n in ast.parse(g.raw(g.DRIVER)).body if isinstance(n,ast.FunctionDef)]
ok('every other original driver function keeps its exact code bytes',all(getattr(old,n).__code__.co_code==getattr(new,n).__code__.co_code for n in functions if n!='_exact_product_runtime_preparation_maximum'))
base='files/general-app-v1/'+g.TASK+'/';pre=base+'recovery-'+g.RECOVERY+'/'
identity=new._general_post_journal(d['files'][pre+'original-journal.json']['value'],{'sha256':d['files'][pre+'original-journal.json']['sha256']},s,g.TASK)
ok('actual signed030 original runtime handoff has 30000 ms cap',new._exact_product_runtime_preparation_maximum(s,identity,True)==30000)
for name,key,value in [('wrong version','version_code',568766029),('wrong APK','apk_sha256','0'*64),('wrong version name','version_name','0.568766029.0-hcsn-local-bg'),('wrong target user','target_user',0),('wrong package','target_package','com.jingdong.app.mall')]:
 x=copy.deepcopy(s);x[key]=value
 ok(name+' retains strict 21500 cap',new._exact_product_runtime_preparation_maximum(x,identity,True)==21500)
 refused(name+' cannot observe G1',lambda x=x:g.check_state(x))
ok('no runtime handoff retains original cap',new._exact_product_runtime_preparation_maximum(s,identity,False)==21500)
def change(label,mutator):
 dd=copy.deepcopy(d);ss=copy.deepcopy(s);mutator(dd,ss)
 refused(label,lambda:new.general_reconcile({'general':dd},ss,validate_runtime=False))
change('30001 ms rejected',lambda d,s:d['files'][base+'GENERAL-PERMISSION-START.json']['value'].__setitem__('deadline_elapsed_ms',942065846))
change('start/end interval mismatch rejected',lambda d,s:d['files'][base+'GENERAL-PERMISSION-RESULT.json']['value'].__setitem__('started_elapsed_ms',942035846))
change('permission owner mismatch rejected',lambda d,s:d['files'][base+'GENERAL-PERMISSION-START.json']['value'].__setitem__('owner_sha256','0'*64))
change('permission original bytes mismatch rejected',lambda d,s:d['files'][base+'GENERAL-PERMISSION-START.json'].__setitem__('sha256','0'*64))
change('permission worker pending rejected',lambda d,s:d['files'][base+'GENERAL-PERMISSION-RESULT.json']['value'].__setitem__('worker_drained',False))
change('wrong scope rejected',lambda d,s:d['files'][base+'GENERAL-PERMISSION-RESULT.json']['value'].__setitem__('scope_sha256','0'*64))
change('false absence receipt rejected',lambda d,s:d['files'][pre+'RESULT.json']['value'].__setitem__('current_absence_verified',False))
change('unretired journal remains unknown',lambda d,s:d['files'][pre+'RESULT.json']['value'].__setitem__('journal_retired',False))
change('absence proof target mismatch rejected',lambda d,s:d['files'][pre+'absence-proof.json']['value'].__setitem__('target_sha256','0'*64))
change('absence proof removed rejected',lambda d,s:d['files'].pop(pre+'absence-proof.json'))
census={'power':{'displays':{}},'tasks':{k:{}for k in ('live_tasks','internal','visible','hidden')}}
class Fake:
 def __init__(self,rows):self.rows=rows;self.calls=0;self.outputs=[]
 def release_absence_census(self,*args):
  self.calls+=1
  return self.rows[self.calls-1]
 def put(self,path,raw):self.outputs.append(json.loads(raw))
 encoded=staticmethod(new.encoded)
f=Fake([(copy.deepcopy(census),b'1 init\n'),(copy.deepcopy(census),b'1 init\n')]);out=g.observe_absence(f,None,copy.deepcopy(s),root)
ok('two fresh complete absence samples required without input',len(out)==2 and f.calls==2 and f.outputs[-1]['current_absence_verified']is True and f.outputs[-1]['stop_requests_dispatched']==0)
for kind in ('display','task','process','remote','second-sample'):
 one=copy.deepcopy(census);two=copy.deepcopy(census);process=b'1 init\n'
 if kind=='display':one['power']['displays'][1054]={}
 if kind=='task':one['tasks']['hidden']['owned']={'task_id':1338}
 if kind=='process':process=(str(s['pid'])+' helper\n').encode()
 if kind=='remote':process=('999 '+s['remote']+'\n').encode()
 if kind=='second-sample':two['power']['displays'][1054]={}
 fake=Fake([(one,process),(two,b'1 init\n')])
 refused('outer '+kind+' does not retire HOST session',lambda fake=fake:g.observe_absence(fake,None,copy.deepcopy(s),root))
 ok('outer '+kind+' never marks partial proof complete',fake.outputs[-1]['current_absence_verified']is False)
state_bad=copy.deepcopy(s);state_bad['task']['generation']='0'*36
refused('outer generation mismatch rejected',lambda:g.absent(state_bad,census,b'1 init\n'))
# No Phone or main() is invoked by any qualification path.
result={'schema':'hepta.g1.cleanup030.host-qualification.v1','passed':True,'checks':checks,'check_count':len(checks),'expected_refusals':sum('expected_refusal'in c for c in checks),'phone_operations':0,'actual_original_full_chain_validated':True,'current_phone_absence_verified':False,'business_success':False,'fixture_domain':'HOST_ONLY_NO_PHONE'}
(root/'QUALIFICATION.json').write_bytes(new.encoded(result))
manifest={'schema':'hepta.g1.cleanup030.host-delivery.v1','passed':True,'entry':new.reference(entry),'qualification':new.reference(root/'QUALIFICATION.json'),'original_driver':new.reference(g.DRIVER),'actual030_jar':new.reference(g.JAR),'original_state':new.reference(g.ORIGINAL/'STATE-AFTER.json'),'actual_record_mapping':new.reference(root/'ORIGINAL-RECORD-MAPPING.json'),'old_driver_modified':False,'phone_operations':0,'phone_observation_not_executed':True,'sole_consumer_change':'three exact product literals in _exact_product_runtime_preparation_maximum','old_interval_checks_unchanged':True,'same_original_G1_recovery_only':True,'existing_failed_business_result_preserved':True,'ordinary_cleanup_button_not_repeated':True,'no_physical_screen_input':True,'outer_release_mode':'READ_ONLY_ALREADY_ABSENT_TWO_NEW_CENSUSES','present_outer_is_refused_without_stop':True,'old_original_eight_second_census_window':True,'command':['python3','-I','-B',str(entry),'observe-release','--state-sha256',g.STATE_SHA]}
(root/'DELIVERY.json').write_bytes(new.encoded(manifest))
print(json.dumps({'passed':True,'checks':len(checks),'expected_refusals':result['expected_refusals'],'entry':manifest['entry'],'qualification':manifest['qualification'],'delivery':new.reference(root/'DELIVERY.json'),'phone_operations':0}))
