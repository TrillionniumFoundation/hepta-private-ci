#!/usr/bin/env python3
"""Qualify the exact supplied final JAR; no APK/device/network operations or production edits."""
from pathlib import Path
import argparse,hashlib,json,subprocess,traceback,zipfile
D=Path(__file__).resolve().parent
EXPORTS=['--add-exports','java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED','--add-exports','java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED']
def ref(p):
 p=Path(p);b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def pin(v):
 p=Path(v['path']);assert ref(p)==v, 'pinned input changed: '+str(p);return p
def put(p,v):
 with p.open('x') as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write('\n')
def main():
 p=argparse.ArgumentParser();p.add_argument('--jar',required=True);p.add_argument('--jar-sha256',required=True);p.add_argument('--inputs-sha256',required=True);p.add_argument('--out',required=True);a=p.parse_args()
 O=Path(a.out);O.mkdir();summary={'schema':'hepta.flight020-final-jar-qualification.v1','pass':False,'phone_operations':0,'socket_calls':0,'business_success_claimed':False,'runs':[]}
 def run(name,args):
  args=list(map(str,args));put(O/(name+'.argv.json'),args);r=subprocess.run(args,capture_output=True,timeout=180)
  (O/(name+'.stdout')).write_bytes(r.stdout);(O/(name+'.stderr')).write_bytes(r.stderr)
  result={'name':name,'exit_code':r.returncode,'argv':ref(O/(name+'.argv.json')),'stdout':ref(O/(name+'.stdout')),'stderr':ref(O/(name+'.stderr'))};summary['runs'].append(result);print(name,r.returncode,flush=True)
  if r.returncode:raise RuntimeError(name+': '+r.stderr.decode(errors='replace')[-4000:])
  return r.stdout
 try:
  ip=D/'QUALIFIER-INPUTS.json';assert ref(ip)['sha256']==a.inputs_sha256
  inputs=json.loads(ip.read_text());paths={k:pin(v) for k,v in inputs['files'].items()}
  for v in inputs['tree_files']:pin(v)
  jar=Path(a.jar).resolve();assert ref(jar)['sha256']==a.jar_sha256;summary['actual_final_jar']=ref(jar);summary['inputs']=ref(ip)
  with zipfile.ZipFile(jar) as z:
   assert len(z.namelist())==len(set(z.namelist()))
   for name,sha in inputs['qualified_class_sha256'].items():assert hashlib.sha256(z.read(name)).hexdigest()==sha, 'qualified class mismatch '+name
  summary['all_seven_overlay_class_bytes_match']=True
  T=O/'tools';T.mkdir();C=O/'tests';C.mkdir();E=O/'empty';E.mkdir()
  run('compile-tools',[paths['javac'],*EXPORTS,'-encoding','UTF-8','-d',T,paths['budget_patcher'],paths['budget_verifier'],paths['normal_patcher'],paths['normal_verifier']])
  cp=':'.join(map(str,[jar,paths['aosp_json'],paths['android_jar']]))
  run('compile-tests',[paths['javac'],'--release','8','-encoding','UTF-8','-proc:none','-implicit:none','-sourcepath',E,'-cp',cp,'-d',C,paths['budget_test'],paths['normal_test'],paths['clock_port']])
  java=paths['java'];base=paths['original019'];testcp=str(C)+':'+cp
  groups={}
  for name,args,count in [
   ('joint-budget',[java,'-Xverify:all','-cp',testcp,'org.trillionnium.hepta.background.PrepareBrokerBudgetRegression',paths['journal'],paths['permission_start']],36),
   ('budget-inverse',[java,*EXPORTS,'-cp',T,'VerifyPrepareBrokerBudget',base,jar],31),
   ('normal-close',[java,'-Xverify:all','-cp',testcp,'org.trillionnium.hepta.local.NormalEmptyCloseRegression',paths['journal']],57),
   ('normal-inverse',[java,*EXPORTS,'-cp',T,'VerifyNormalEmptyClose',base,jar],17),
   ('original-client',[java,'-Xverify:all','-cp',':'.join(map(str,[inputs['original_client_test_dir'],paths['aosp_json'],jar,paths['android_jar']])),'org.trillionnium.hepta.local.FlightPrepareBudgetRegression'],84),
   ('original-client-inverse',[java,*EXPORTS,'-cp',inputs['original_client_tool_dir'],'VerifyFlightPrepareBudget',paths['original018'],jar],90),
  ]:
   value=json.loads(run(name,args));assert value['pass'] is True and value.get('check_count',value.get('checks'))==count,(name,value)
   if name=='joint-budget':
    for key in ('actual_broker_class_source','actual_parser_class_source','helper_class_source'):assert value[key]=='file:'+str(jar)
   if name=='normal-close':
    for key in ('actual_session_class_source','actual_reply_class_source','actual_origin_class_source'):assert value[key]=='file:'+str(jar)
   if name=='original-client':
    for key in ('budget_class_source','transport_class_source','resource_class_source'):assert value[key]=='file:'+str(jar)
   groups[name]={'checks':count,'pass':True,'report':ref(O/(name+'.stdout'))}
  controlcp=':'.join(map(str,[C,base,paths['aosp_json'],paths['android_jar']]))
  controls={}
  for name,clazz,tail,count in [('original019-budget-counterexample','org.trillionnium.hepta.background.PrepareBrokerBudgetRegression',[paths['journal'],paths['permission_start'],'legacy'],4),('original019-close-counterexample','org.trillionnium.hepta.local.NormalEmptyCloseRegression',[paths['journal'],'legacy'],2)]:
   value=json.loads(run(name,[java,'-Xverify:all','-cp',controlcp,clazz,*tail]));assert value['pass'] is True and value['checks']==count
   controls[name]={'checks':count,'pass':True,'report':ref(O/(name+'.stdout'))}
  summary.update(pass_=True,groups=groups,original019_controls=controls,current_unique_checks=315,original019_control_checks=6,historical_fixture_is_current_authority=False,original_historical_failure_rewritten=False)
  summary['pass']=True
 except BaseException as e:summary.update(error=repr(e),traceback=traceback.format_exc())
 put(O/'SUMMARY.json',summary);print(json.dumps({'pass':summary['pass'],'summary':ref(O/'SUMMARY.json'),'error':summary.get('error')}),flush=True)
 return 0 if summary['pass'] else 1
if __name__=='__main__':raise SystemExit(main())
