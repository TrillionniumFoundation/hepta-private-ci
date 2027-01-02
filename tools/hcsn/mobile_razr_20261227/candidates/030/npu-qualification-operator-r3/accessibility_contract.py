"""Observe actual service binding; restore only this trial's removed Hepta item."""
import re,time
from operator_common import need,encoded,put,pin,PKG
HEPTA=PKG+'/'+PKG+'.HeptaAccessibilityService'
LABEL='Hepta \u624b\u673a\u52a9\u624b'
def components(raw):
 need(isinstance(raw,str)and len(raw)<=8192 and '\x00'not in raw,'bounded service setting');value=raw.strip()
 if value in ('','null'):return set()
 out=set()
 for token in value.split(':'):
  need(re.fullmatch(r'[A-Za-z0-9_.]+/[A-Za-z0-9_.$]+',token),'valid service component')
  package,cls=token.split('/');out.add(package+'/'+(package+cls if cls.startswith('.')else cls))
 return out
def binding(access_raw,services_raw):
 access=access_raw.decode('utf-8','strict');services=services_raw.decode('utf-8','strict')
 need(len(access_raw)<=1048576 and len(services_raw)<=1048576,'bounded service dumps')
 need(re.findall(r'^currentUserId=(\d+)\s*$',access,re.M)==['0'],'original current user')
 states=re.split(r'(?m)^User state\[\s*\n',access)[1:];current=[s for s in states if re.search(r'^\s+attributes:\{id=0,',s,re.M)]
 need(len(current)==1,'one current user state');state=current[0];sections={}
 for name,next_name in [('Bound','Enabled'),('Enabled','Binding'),('Binding','Crashed')]:
  matches=re.findall(r'^\s+'+name+r' services:\{(.*?)\}\s*\n\s+'+next_name+r' services:',state,re.M|re.S)
  need(len(matches)==1,'one service section '+name);sections[name]=matches[0]
 matches=re.findall(r'^\s+Crashed services:\{([^\n]*)\}\s*$',state,re.M);need(len(matches)==1,'one crashed section');sections['Crashed']=matches[0]
 labels=re.findall(r'Service\[label=([^,\]]+),',sections['Bound'])
 enabled={next(iter(components(x)))for x in re.findall(r'\{([^{}\s]+/[^{}\s]+)\}',sections['Enabled'])}
 records=list(re.finditer(r'^  \* ServiceRecord\{[^\n]*\}\s*$',services,re.M));actual=[]
 for i,match in enumerate(records):
  if re.search(r'\bu0 '+re.escape(PKG)+r'/(?:\.|'+re.escape(PKG)+r'\.)HeptaAccessibilityService\b',match.group()):
   end=records[i+1].start()if i+1<len(records)else len(services);block=services[match.end():end].split('\n  Connection bindings to services:',1)[0]
   process=re.findall(r'^\s+app=ProcessRecord\{\S+ (\d+):'+re.escape(PKG)+r'/u0a481\}\s*$',block,re.M)
   live=(len(process)==1 and 'permission=android.permission.BIND_ACCESSIBILITY_SERVICE'in block and
     re.search(r'^\s+binder=android\.os\.BinderProxy@\S+\s*$',block,re.M)is not None and
     re.search(r'^\s+requested=true received=true hasBound=true doRebind=(?:true|false)\s*$',block,re.M)is not None and
     re.search(r'Client AppBindRecord\{[^\n]*:system/1000\}',block)is not None)
   actual.append({'process_pid':int(process[0])if len(process)==1 else None,'live_binder':bool(live)})
 healthy=(len(actual)==1 and actual[0]['live_binder']and labels.count(LABEL)==1 and HEPTA in enabled and PKG not in sections['Binding']and PKG not in sections['Crashed'])
 return {'hepta_bound':healthy,'hepta_service_records':actual,'bound_labels':labels,'enabled_components':sorted(enabled),
  'binding_section':sections['Binding'],'crashed_section':sections['Crashed'],'settings_text_mentions_used_as_binding_proof':False}
def settings(phone,label):
 value={}
 for user in (0,10):
  for name in ('enabled_accessibility_services','accessibility_enabled'):
   raw,_=phone.call(label+'-'+str(user)+'-'+name.replace('_','-'),['settings','--user',str(user),'get','secure',name])
   value[str(user)+':'+name]=raw.decode('utf-8','strict')
 return value
def snapshot(phone,label):
 value=settings(phone,label);access,_=phone.call(label+'-manager',['dumpsys','accessibility']);services,_=phone.call(label+'-services',['dumpsys','activity','services',PKG])
 record={'schema':'hepta.qualification-accessibility-observation.v1','settings':value,'binding':binding(access,services),
  'accessibility_dump':pin(phone.out/(label+'-manager.stdout')),'services_dump':pin(phone.out/(label+'-services.stdout'))}
 path=phone.out/(label+'.json');put(path,encoded(record));return record,pin(path)
def before_required(before):
 need(HEPTA in components(before['settings']['0:enabled_accessibility_services'])and
  before['settings']['0:accessibility_enabled'].strip()=='1'and before['binding']['hepta_bound']is True,'Hepta originally enabled and actually bound')
def restore_plan(before,after,completion,allow_hepta_binding=False):
 before_required(before)
 need(completion.get('original_instrumentation_finished')is True and completion.get('original_instrumentation_process_absent')is True,'original instrumentation fully exited before restore')
 need(completion.get('native_cleanup_known')is True or completion.get('probe_entry_excluded')is True,'positive cleanup or actual Java-only exclusion')
 for user in (0,10):
  key=str(user)+':enabled_accessibility_services';b=components(before['settings'][key]);a=components(after['settings'][key])
  need(b-{HEPTA}==a-{HEPTA},'non-Hepta service changed; never overwrite')
  need(before['settings'][str(user)+':accessibility_enabled']==after['settings'][str(user)+':accessibility_enabled'],'global accessibility flag changed')
 need(sorted(x for x in before['binding']['bound_labels']if x!=LABEL)==sorted(x for x in after['binding']['bound_labels']if x!=LABEL),'other actual binding changed')
 for key in ('binding_section','crashed_section'):
  need(PKG not in before['binding'][key],'original Hepta not transitional')
  if allow_hepta_binding and key=='binding_section':
   tokens=lambda s:{next(iter(components(x)))for x in re.findall(r'[A-Za-z0-9_.]+/[A-Za-z0-9_.$]+',s)}
   need(tokens(before['binding'][key])==tokens(after['binding'][key])-{HEPTA},'other binding transition changed')
  else:
   need(PKG not in after['binding'][key]and before['binding'][key]==after['binding'][key],'service crashed or transition changed')
 current=after['settings']['0:enabled_accessibility_services'].strip()
 if HEPTA in components(current):return None
 return (current+':'if current not in ('','null')else'')+HEPTA
def final_required(before,after):
 for user in (0,10):
  key=str(user)+':enabled_accessibility_services';need(components(before['settings'][key])==components(after['settings'][key]),'all original enabled components restored')
  need(before['settings'][str(user)+':accessibility_enabled']==after['settings'][str(user)+':accessibility_enabled'],'original global accessibility state')
 need(after['binding']['hepta_bound']is True,'actual Hepta Binder not restored')
 need(sorted(before['binding']['bound_labels'])==sorted(after['binding']['bound_labels']),'original actual bound set')
def restore_after_finish(phone,before,completion):
 after,after_ref=snapshot(phone,'accessibility-post-finish');proposed=restore_plan(before,after,completion)
 report={'schema':'hepta.qualification-accessibility-recovery.v1','initial_observation':after_ref,
  'single_component_restore_attempted':False,'other_components_rewritten':False,'global_accessibility_flag_written':False,'completion':completion}
 if proposed is not None:
  need(settings(phone,'accessibility-before-write')==after['settings'],'settings changed before the one write')
  put(phone.out/'ACCESSIBILITY-RESTORE-INTENT.json',encoded({'component':HEPTA,'user':0,'observed':after['settings'],'proposed_user0_value':proposed,'maximum_writes':1,'automatic_retry':False}))
  report['single_component_restore_attempted']=True
  phone.call('restore-original-hepta-once',['settings','--user','0','put','secure','enabled_accessibility_services',proposed])
 observations=[]
 for attempt in range(6):
  observed,ref=snapshot(phone,'accessibility-rebound-'+str(attempt));observations.append(ref);restore_plan(before,observed,completion,allow_hepta_binding=True)
  if observed['binding']['hepta_bound']:
   final_required(before,observed);report.update(passed=True,actual_bound_service_verified=True,observations=observations,original_components_restored=True)
   path=phone.out/'ACCESSIBILITY-RECOVERY.json';put(path,encoded(report));return pin(path)
  if attempt<5:time.sleep(0.25)
 raise RuntimeError('no actual Binder rebind; no second settings write')
