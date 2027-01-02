"""Check exact saved build-report bytes and load()'s report contracts, without Phone imports."""
import argparse,ast,hashlib,json,re
from pathlib import Path
def require(v,message):
 if not v:raise RuntimeError('BUILD_REPORT_CONTRACT:'+message)
def closed(data):
 def pairs(items):
  result={}
  for k,v in items:
   require(k not in result,'duplicate JSON field '+k);result[k]=v
  return result
 value=json.loads(data,object_pairs_hook=pairs,parse_constant=lambda v:require(False,'nonfinite JSON'))
 require(type(value)is dict,'report must be an object');return value
def main():
 p=argparse.ArgumentParser();p.add_argument('--wrapper',required=True,type=Path);p.add_argument('--native-report',required=True,type=Path);p.add_argument('--getter-report',required=True,type=Path);p.add_argument('--out',required=True,type=Path);a=p.parse_args()
 wrapper=a.wrapper.read_bytes();require(hashlib.sha256(wrapper).hexdigest()=='3639cf0b7b8cb0d32ba213f7b32d80a29540aa1813e78f4a2c2d7c6d80090e14','exact final wrapper')
 nodes={n.targets[0].id:n.value for n in ast.parse(wrapper).body if isinstance(n,ast.Assign)and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)}
 native_pin=ast.literal_eval(nodes['NATIVE_BUILD_PIN']);getter_pin=ast.literal_eval(nodes['GETTER_BUILD_PIN'])
 native_root=Path(ast.literal_eval(nodes['NATIVE_ROOT'].args[0]));getter_path=Path(ast.literal_eval(nodes['GETTER_BUILD'].args[0]))
 inputs=[]
 def read(path,pin):
  data=path.read_bytes();require((len(data),hashlib.sha256(data).hexdigest())==pin,'exact real report '+str(path));inputs.append({'path':str(path),'bytes':len(data),'sha256':pin[1]});return closed(data)
 n=read(a.native_report,native_pin);g=read(a.getter_report,getter_pin)
 refs=[]
 def ref(r,role,maximum=24*1024*1024):
  require(type(r)is dict and set(r)=={'path','bytes','sha256'},'reference fields '+role)
  require(type(r['path'])is str and Path(r['path']).is_absolute()and '..'not in Path(r['path']).parts,'absolute reference '+role)
  require(type(r['bytes'])is int and 0<=r['bytes']<=maximum,'reference length '+role)
  require(type(r['sha256'])is str and re.fullmatch('[0-9a-f]{64}',r['sha256'])is not None,'reference digest '+role)
  refs.append({'role':role,**r})
 require(n.get('schema')=='hepta.calculator032.fixed-retained-owner-native-build.v1'and n.get('passed')is True and n.get('fixed_target')==16344 and n.get('phone_executed')is False,'native schema/status/scope')
 require(n['source']['sha256']=='2ef87ea9e374d74521f94976a13257ebede6bf90167e1cd6ac30c211dcbbdf23'and n['header']['sha256']=='bd334ea684a26d7f5116b6e4b6b28ab5d8007bcc8dec17b48511f6d2cc703d23'and n['binary']['path']==str(native_root/'owner'),'native source/header/binary path')
 for key in('source','header','binary','compile','diff','original_process_frame','original_process_fields','original_journal','failed_original_recovery_once'):ref(n[key],'native.'+key)
 require(g.get('schema')=='hepta.vd1059-readonly-getter-build.v1'and g.get('passed')is True and g.get('phone_calls')==0 and g.get('android_execution')is False,'getter schema/status/scope')
 require([c['label']for c in g['commands']]==['javac','compile-host-test','host-contracts','d8']and all(c['exit_code']==0 for c in g['commands']),'getter commands')
 require(g['host_tests']['passed']is True and g['host_tests']['phone_calls']==g['host_tests']['binder_calls']==0,'getter HOST tests')
 for key in('sources','tools','class_files'):
  require(type(g[key])is list,'getter reference collection')
  for i,r in enumerate(g[key]):ref(r,'getter.'+key+'.'+str(i),256*1024*1024)
 for c in g['commands']:
  for stream in('stdout','stderr'):ref(c[stream],'getter.'+c['label']+'.'+stream)
 require(g['artifact']['path']==str(getter_path.parent/'probe.dex'),'getter exact DEX path');ref(g['artifact'],'getter.artifact')
 require((n['binary']['bytes'],n['binary']['sha256'])==(37960,'f8effb39ba99892e325e4a3ef0dac8059e55b0a64ce4abdec4819e3964879507'),'actual native artifact')
 require((g['artifact']['bytes'],g['artifact']['sha256'])==(14636,'81f01bcf6e292b583be5d79fc6d1d887983d86f41ae99190fa1fca19a8cae3ef'),'actual getter artifact')
 report={'schema':'hepta.calculator032.actual-build-report-compatibility.v1','passed':True,'scope':'exact actual report bytes plus load report-field/path/reference metadata contract','wrapper_sha256':hashlib.sha256(wrapper).hexdigest(),'inputs':inputs,'native_pin':list(native_pin),'getter_pin':list(getter_pin),'required_reference_count':len(refs),'required_references':refs,'all_required_reference_metadata_compatible':True,'referenced_content_reread_by_this_check':False,'remaining_actual_load_step':'root must run unchanged check-evidence at the canonical HOST path to reread actual references and frozen controller preparation closure','phone_calls':0,'h_calls':0,'candidate_imported':False,'native_executed':False,'getter_executed':False}
 with a.out.open('x')as f:json.dump(report,f,indent=2);f.write('\n')
 print(json.dumps({'passed':True,'required_reference_count':len(refs),'report':str(a.out),'phone_calls':0,'referenced_content_reread_by_this_check':False}))
if __name__=='__main__':main()
