"""Read-only parsing of actual platform accessibility / ActivityManager bindings.

The installer never enables, disables, reconnects or starts a service here.
Fixtures must be qualified against this device's retained dump before use.
"""
import re

PACKAGE='org.trillionnium.hepta.local'
COMPONENT=PACKAGE+'/'+PACKAGE+'.HeptaAccessibilityService'
LABEL='Hepta 手机助手'
UID=10481

def need(ok,code):
    if not ok:raise RuntimeError('A11Y_'+code)

def component(value):
    need(type(value) is str and re.fullmatch(r'[A-Za-z0-9_.]+/[A-Za-z0-9_.$]+',value),'COMPONENT_MALFORMED')
    package,name=value.split('/',1)
    return package+'/'+(package+name if name.startswith('.') else name)

def unique_line(text,name):
    matches=list(re.finditer(r'(?m)^[ \t]*'+re.escape(name)+r':\{',text))
    need(len(matches)==1,'MANAGER_'+name.upper().replace(' ','_')+'_AMBIGUOUS')
    start=offset=matches[0].end();depth=1
    while offset<len(text) and depth:
        if text[offset]=='{':depth+=1
        elif text[offset]=='}':depth-=1
        offset+=1
    need(depth==0 and re.match(r'[ \t]*(?:\r?\n|$)',text[offset:]) is not None,'MANAGER_SET_TRUNCATED')
    return text[start:offset-1]

def component_set(value):
    found=re.findall(r'\{([A-Za-z0-9_.]+/[A-Za-z0-9_.$]+)\}',value)
    remainder=re.sub(r'\{[A-Za-z0-9_.]+/[A-Za-z0-9_.$]+\}','',value)
    need(re.fullmatch(r'[\s,]*',remainder) is not None,'MANAGER_COMPONENT_SET_MALFORMED')
    canonical=[component(x) for x in found];need(len(canonical)==len(set(canonical)),'MANAGER_DUPLICATE_COMPONENT')
    return set(canonical)

def service_rows(value):
    result=[];offset=0
    while offset<len(value):
        while offset<len(value) and value[offset] in ' ,\t\r\n':offset+=1
        if offset==len(value):break
        need(value.startswith('Service[',offset),'BOUND_ROW_MALFORMED')
        start=offset+len('Service[');offset=start;depth=1
        while offset<len(value) and depth:
            if value[offset]=='[':depth+=1
            elif value[offset]==']':depth-=1
            offset+=1
        need(depth==0,'BOUND_ROW_TRUNCATED');result.append(value[start:offset-1])
    return result

def manager_state(raw,settings):
    need(type(raw) is str and 0<len(raw.encode())<=2097152,'MANAGER_BOUNDS')
    need(re.findall(r'(?m)^currentUserId=(\d+)\s*$',raw)==['0'],'FOREGROUND_USER_CHANGED')
    need(settings.get('0:accessibility_enabled')=='1','OWNER_ACCESSIBILITY_DISABLED')
    secure=settings.get('0:enabled_accessibility_services')
    need(type(secure) is str and secure not in ('','null'),'ENABLED_SETTINGS_ABSENT')
    values=[component(x) for x in secure.split(':')]
    need(len(values)==len(set(values)) and COMPONENT in values,'HEPTA_NOT_ENABLED')
    starts=list(re.finditer(r'(?m)^User state\[\s*$',raw));blocks=[]
    for index,match in enumerate(starts):
        end=starts[index+1].start() if index+1<len(starts) else len(raw)
        block=raw[match.end():end]
        if re.findall(r'(?m)^\s*attributes:\{id=(\d+),',block)==['0']:blocks.append(block)
    need(len(blocks)==1,'OWNER_MANAGER_STATE_AMBIGUOUS');block=blocks[0]
    enabled=component_set(unique_line(block,'Enabled services'))
    binding=component_set(unique_line(block,'Binding services'));crashed=component_set(unique_line(block,'Crashed services'))
    need(enabled==set(values),'ENABLED_MANAGER_SETTINGS_DIFFER')
    need(COMPONENT not in crashed,'HEPTA_CRASHED')
    rows=service_rows(unique_line(block,'Bound services'))
    labels=[]
    for row in rows:
        label=re.match(r'label=([^,]+),',row);need(label is not None,'BOUND_LABEL_MALFORMED');labels.append(label.group(1))
    need(labels.count(LABEL)<=1,'HEPTA_BOUND_LABEL_AMBIGUOUS')
    return {'current_user':0,'owner_uid':UID,'component':COMPONENT,'enabled_components':sorted(enabled),
            'hepta_enabled':True,'hepta_crashed':False,'hepta_binding':COMPONENT in binding,
            'hepta_manager_bound':labels.count(LABEL)==1,'manager_bound_label':LABEL}

def activity_binding(raw):
    need(type(raw) is str and 0<len(raw.encode())<=2097152,'ACTIVITY_BOUNDS')
    active=re.findall(r'(?ms)^  User 0 active services:\s*\n(.*?)(?=^  User \d+ active services:|^  Connection bindings to services:|^  Pending services:|\Z)',raw)
    need(len(active)<=1,'OWNER_ACTIVE_SERVICE_SECTION_AMBIGUOUS')
    if not active:return {'service_present':False,'service_connected':False}
    raw=active[0]
    starts=list(re.finditer(r'(?m)^\s*\* ServiceRecord\{([^\r\n]+)\}\s*$',raw));matches=[]
    for index,match in enumerate(starts):
        names=re.findall(r'\bu0\s+([A-Za-z0-9_.]+/[A-Za-z0-9_.$]+)',match.group(1))
        if len(names)==1 and component(names[0])==COMPONENT:
            end=starts[index+1].start() if index+1<len(starts) else len(raw)
            need(re.search(r'\bc:android\s*$',match.group(1)) is not None,'ACTIVITY_SERVICE_CALLER_CHANGED')
            matches.append(raw[match.end():end])
    need(len(matches)<=1,'ACTIVITY_SERVICE_AMBIGUOUS')
    if not matches:return {'service_present':False,'service_connected':False}
    block=matches[0]
    need(re.findall(r'(?m)^\s*packageName=(\S+)\s*$',block)==[PACKAGE],'ACTIVITY_SERVICE_PACKAGE_CHANGED')
    need(re.findall(r'(?m)^\s*processName=(\S+)\s*$',block)==[PACKAGE],'ACTIVITY_SERVICE_PROCESS_CHANGED')
    need(re.findall(r'(?m)^\s*permission=(\S+)\s*$',block)==['android.permission.BIND_ACCESSIBILITY_SERVICE'],'ACTIVITY_SERVICE_PERMISSION_CHANGED')
    intents=re.findall(r'(?m)^\s*intent=\{cmp=([A-Za-z0-9_.]+/[A-Za-z0-9_.$]+)\}\s*$',block)
    need(len(intents)==2 and all(component(x)==COMPONENT for x in intents),'ACTIVITY_SERVICE_COMPONENT_CHANGED')
    need(re.findall(r'(?m)^\s*recentCallingPackage=(\S+)\s*$',block)==['android']
         and re.findall(r'(?m)^\s*recentCallingUid=(\d+)\s*$',block)==['1000'],'ACTIVITY_SERVICE_SYSTEM_BINDING_CHANGED')
    app=re.findall(r'(?m)^\s*app=ProcessRecord\{[^\r\n]*? (\d+):'+re.escape(PACKAGE)+r'/u0a481\}\s*$',block)
    if not app:
        need(re.findall(r'(?m)^\s*app=(\S+)\s*$',block)==['null'],'ACTIVITY_SERVICE_WRONG_UID_OR_PROCESS')
        return {'service_present':True,'service_connected':False}
    need(len(app)==1 and int(app[0])>0,'ACTIVITY_SERVICE_PROCESS_AMBIGUOUS')
    bindings=re.findall(r'(?m)^\s*requested=(true|false) received=(true|false) hasBound=(true|false) doRebind=(true|false)\s*$',block)
    binder=re.findall(r'(?m)^\s*binder=(\S+)\s*$',block)
    system_client=re.findall(r'(?m)^\s*\* Client AppBindRecord\{[^\r\n]+ ProcessRecord\{[^\r\n]+ \d+:system/1000\}\}\s*$',block)
    need(len(bindings)==1 and len(binder)==1 and len(system_client)==1,'ACTIVITY_SERVICE_CURRENT_BINDING_AMBIGUOUS')
    connected=bindings==[('true','true','true','false')] and re.fullmatch(r'android\.os\.BinderProxy@[0-9a-fA-F]+',binder[0]) is not None
    return {'service_present':True,'service_connected':connected,'owner_uid':UID,'process_id':int(app[0]),'component':COMPONENT}

def require_connected(manager_raw,activity_raw,settings):
    manager=manager_state(manager_raw,settings);activity=activity_binding(activity_raw)
    need(manager['hepta_manager_bound'] and not manager['hepta_binding'],'HEPTA_NOT_BOUND')
    need(activity['service_present'] and activity['service_connected'],'HEPTA_BINDER_NOT_CONNECTED')
    return {'schema':'hepta.030.actual-accessibility-binding.v1','passed':True,'component':COMPONENT,'owner_uid':UID,
            'manager':manager,'activity_service':activity,'settings_only_evidence_accepted':False,
            'app_static_callback_directly_observed':False,'service_settings_changed':False,'service_start_requested':False}
