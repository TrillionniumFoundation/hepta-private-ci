"""Independent saved metadata joins only; no project import or numeric replay."""
import ast
from collections import Counter
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import struct

R = Path('/workspace/library-files/hepta_private_ci_29c216_recovery2')
S = R/'runtime_hia/hia_cash_hybrid_v1'
A = R/'hia_cash_hybrid_actual_v1'
O = R/'hia_cash_hybrid_root_v1'
HERE = Path(__file__).resolve().parent
TASK = 'ndu-hia-next64-cash-hybrid-29c21622-v1'
MF = {'bytes':4784,'sha256':'8e6e7c60302e4e269a0dd636e03d34207214d0e32c7fa2b0ceff287d623d240d'}
checks = Counter()
readset = {}

def check(ok, group, why):
    if ok is not True:
        raise AssertionError(group+':'+why)
    checks[group] += 1

def pin(b):
    return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}

def token(s):
    return [s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_uid,s.st_gid,s.st_nlink]

def whole(p):
    check(p.is_absolute() and p==p.resolve(),'read','canonical path')
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        st=os.fstat(fd)
        check(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and 0<=st.st_size<=32<<20,'read','regular bounded whole')
        chunks=[]
        while True:
            b=os.read(fd,65536)
            if not b:break
            chunks.append(b)
        raw=b''.join(chunks)
        check(len(raw)==st.st_size and token(st)==token(os.fstat(fd))==token(p.lstat()),'read','stable complete bytes')
    finally:os.close(fd)
    rec={'pin':pin(raw),'token':token(st)}
    if str(p) in readset:check(readset[str(p)]==rec,'read','repeated original unchanged')
    readset[str(p)]=rec
    return raw,rec

def decode(raw, floats=False):
    def pairs(v):
        d={}
        for k,x in v:
            check(k not in d,'json','duplicate key');d[k]=x
        return d
    def nofloat(s):raise ValueError('JSON float outside tool/mutation envelope')
    def finite(s):
        x=float(s)
        check(math.isfinite(x),'json','finite metadata float')
        return x
    def bad(s):raise ValueError('JSON constant '+s)
    return json.loads(raw,object_pairs_hook=pairs,parse_float=finite if floats else nofloat,parse_constant=bad)

def document(p,floats=False):
    raw,rec=whole(p)
    return decode(raw,floats),raw,rec

def same(a,b):
    if type(a) is not type(b):return False
    if type(a) is dict:return set(a)==set(b) and all(same(a[k],b[k]) for k in a)
    if type(a) is list:return len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
    return a==b

def equal(a,b,group,why):check(same(a,b),group,why)

def integer(x,lo=0,hi=2**64-1):return type(x) is int and lo<=x<=hi

mf,mraw,mobs=document(S/'SOURCE_MANIFEST.json')
equal(pin(mraw),MF,'source','unique MF')
names=set(mf['files'])|{'SOURCE_MANIFEST.json'}
equal({p.relative_to(S).as_posix() for p in S.rglob('*') if p.is_file()},names,'source','exact 30 source names')
check(len(names)==30,'source','30 source files')
check(all(not p.is_symlink() for p in S.rglob('*')),'source','no symlink')
source={'manifest':MF,'manifest_token':mobs['token'],'files':{}}
for name,p in mf['files'].items():
    raw,obs=whole(S/name);equal(obs['pin'],p,'source','MF:'+name);source['files'][name]=obs
    if name.endswith('.py'):ast.parse(raw,filename=name)
plan,planraw,planobs=document(O/'EXECUTION_PLAN.json')
review,reviewraw,reviewobs=document(O/'ROOT_REVIEW.json')
owner,ownerobs=whole(O/'RUN_HYBRID.py');ast.parse(owner)
equal(planobs['pin'],{'bytes':4908,'sha256':'55c7348af0e71d642ce75db1a978d1bd6aebe5d923d0e425837c9e6fce2fadd0'},'root','final plan')
equal(ownerobs['pin'],{'bytes':15013,'sha256':'e885abc170c6f4a0f982cf76012555af4e23e12faf9c23c292488fe51b483fb9'},'root','final owner')
equal(plan['runner'],ownerobs['pin'],'root','runner pin')
check(plan['schema']=='hepta.hia-next64.hybrid-root-plan.v1' and plan['provider']=='root_local_process','root','local provider')
check(review['schema']=='hepta.hia-next64.cash-hybrid.root-review.v1' and plan['task']==review['task']==TASK,'root','schema/task')
check(review['approved'] is True and set(review['flags'])=={'complete_source_and_object_review','host_abi_and_compiler_observed','bounded_stage_adaptation_reviewed','complete_saved_chain_reviewed'} and all(v is True for v in review['flags'].values()),'root','exact flags')
equal(review['execution_plan'],planobs['pin'],'root','review plan')
equal(review['source_manifest'],MF,'root','review source')
equal(plan['source_manifest'],MF,'root','plan source')
check(plan['source']==str(S) and plan['output']==str(A),'root','exact source/actual namespace')
inputs,_,_=document(A/'ROOT_INPUTS.json')
equal(inputs['source'],source,'source','whole root source snapshot/current tokens')
equal(inputs['plan'],planobs['pin'],'root','root inputs plan')
equal(inputs['review'],reviewobs['pin'],'root','root inputs review')
host,_,_=document(O/'HOST_OBSERVATION.json')
check(host['system']=='Linux' and host['machine']=='x86_64' and host['byteorder']=='little','root','recorded ABI')
equal(host['tools'],plan['tools'],'root','observed tool contract')
equal(host['source_manifest'],MF,'root','host source')
for name,identity in plan['tools'].items():
    raw,obs=whole(Path(identity['path']))
    equal(obs,inputs['tools'][name],'tools','whole tool and exact original token:'+name)
    equal(obs['pin'],{'bytes':identity['bytes'],'sha256':identity['sha256']},'tools','declared identity')
root_result,rootraw,rootobs=document(A/'ROOT_RESULT.json')
check(root_result['schema']=='hepta.hia-next64.hybrid-root-result.v1' and root_result['task']==TASK and root_result['passed'] is True and root_result['errors']==[],'root','successful root result')
equal(root_result['plan'],planobs['pin'],'root','result plan')
equal(root_result['review'],reviewobs['pin'],'root','result review')
equal(root_result['source_manifest'],MF,'root','result source')
check(root_result['full_Gplus_HIA'] is False and integer(root_result['new_math_roots_in_reader']) and root_result['new_math_roots_in_reader']==0,'scope','not full HIA/new roots')

extras={'compile':['hybrid_cash_gplus'],'native':['HIA_CALLS.jsonl'],'saved':['saved_reader/RESULT.json','saved_reader/MUTATIONS.json','saved_reader/HIA_CALLS_REVIEW.json','saved_reader/HYBRID_RESULT.json']}
prior=None;stage_observations={};expected_actual={'ROOT_INPUTS.json','ROOT_RESULT.json','ROOT_EXEC_ORIGINALS.json'}
for stage in ['compile','native','saved']:
    p,_,pobs=document(A/stage/'PROCESS.json');n,_,_=document(A/stage/'NORMAL.json')
    check(p['schema']=='hepta.hia-next64.hybrid-stage-process.v1' and p['stage']==stage,'stage','identity:'+stage)
    check(type(p['returncode']) is int and p['returncode']==0 and p['timed_out'] is False and p['launch_or_wait_error'] is None and p['signals']==[],'stage','clean terminal:'+stage)
    check(integer(p['pid'],1) and integer(p['elapsed_ns'],1) and p['elapsed_ns']<plan['stages'][stage]['limits']['wall_seconds']*10**9,'stage','bounded observation:'+stage)
    equal(p['argv'],plan['stages'][stage]['argv'],'stage','exact argv:'+stage)
    equal(p['limits'],plan['stages'][stage]['limits'],'stage','exact limits:'+stage)
    equal(p['source_before'],source,'source','stage source before:'+stage)
    equal(p['source_after'],source,'source','stage source after:'+stage)
    equal(n,{'stage':stage,'argv':p['argv'],'limits':p['limits'],'source':MF,'parent':p['parent']},'stage','whole NORMAL:'+stage)
    wanted={}
    if prior is not None:
        wanted={'PROCESS.json':stage_observations[prior]['process']}
        wanted.update(stage_observations[prior]['outputs'])
    equal(p['parent'],wanted,'stage','whole prior process/output join:'+stage)
    expected=set(extras[stage])|{'STDOUT.original','STDERR.original'}
    equal(set(p['outputs']),expected,'stage','complete outputs:'+stage)
    output_obs={}
    for name in expected:
        raw,obs=whole(A/stage/name);output_obs[name]=obs
        equal(obs,p['outputs'][name],'stage','whole output token/pin:'+stage+'/'+name)
        if name=='STDERR.original':check(raw==b'','stage','empty stderr:'+stage)
    for name in ['NORMAL.json','PROCESS.json']+sorted(expected):expected_actual.add(stage+'/'+name)
    equal(root_result['actual_stages'][stage],{'directory':str(A/stage),'process':pobs['pin'],'elapsed_ns':p['elapsed_ns'],'outputs':{k:v['pin'] for k,v in output_obs.items()}},'stage','root stage summary:'+stage)
    stage_observations[stage]={'process':pobs,'outputs':output_obs,'pid':p['pid'],'elapsed_ns':p['elapsed_ns']};prior=stage
equal({p.relative_to(A).as_posix() for p in A.rglob('*') if p.is_file()},expected_actual,'namespace','all 21 actual originals/no extras')
check(len(expected_actual)==21 and len({s['pid'] for s in stage_observations.values()})==3,'stage','three separate child PIDs')

ext,_,_=document(A/'ROOT_EXEC_ORIGINALS.json',floats=True)
check(ext['schema']=='hepta.hia-hybrid.root-exec-originals.v1','external','original envelope schema')
expected_cmd='python3 -E -s -S -B -u '+str(O/'RUN_HYBRID.py')+' --plan '+str(O/'EXECUTION_PLAN.json')+' --review '+str(O/'ROOT_REVIEW.json')
equal(ext['request'],{'cmd':expected_cmd,'workdir':'/','shell':'/bin/bash','login':False,'max_output_tokens':3000,'yield_time_ms':1000},'external','original exact request')
check(integer(ext['start']['session_id'],1) and ext['start']['session_id']==16429 and ext['start']['chunk_id']=='86b27d' and ext['start']['output']=='','external','start session/chunk')
check(ext['terminal']['chunk_id']=='d37381' and type(ext['terminal']['exit_code']) is int and ext['terminal']['exit_code']==0,'external','terminal exit0')
equal(decode(ext['terminal']['output']),{'passed':True,'result':rootobs['pin'],'errors':[]},'external','full external stdout result join')

cases,_,_=document(S/'parent/CASES.json');wire,wireobs=whole(S/'parent/INPUT.txt')
equal(cases['input'],wireobs['pin'],'trace','fixed wire pin')
case_ids=[c['id'] for c in cases['cases']]
check(len(case_ids)==44 and len(set(case_ids))==44,'trace','44 fixed cases')
raw_math,mathobs=whole(A/'native/STDOUT.original');raw_calls,callobs=whole(A/'native/HIA_CALLS.jsonl')
check(raw_math.endswith(b'\n') and raw_calls.endswith(b'\n'),'trace','complete newline EOF')
rows=[decode(s) for s in raw_math.splitlines()];calls=[decode(s) for s in raw_calls.splitlines()]
equal(rows[0],{'kind':'begin','schema':'hepta.native-cash-gplus.trace.v1','cases':44,'mantissa_bits':53,'evaluation_method':0},'trace','math header')
nodes=[x for x in rows if x['kind']=='node']
equal(rows[-1],{'kind':'complete','cases':44,'nodes':len(nodes)},'trace','math EOF')
equal([x['case'] for x in rows if x['kind']=='case'],case_ids,'trace','full fixed case order')
node_counts=Counter(x['case'] for x in nodes);op_counts=Counter(x['op'] for x in nodes)
check(len(nodes)==3851,'trace','3851 retained nodes')
equal(calls[0],{'kind':'begin','schema':'hepta.hia-next64.hybrid.calls.v1','object_sha256':mf['hia_object']['sha256'],'parent_c_sha256':mf['files']['parent/cash_gplus_native.c']['sha256']},'trace','HIA source header')
nr=calls[1:-1]
check(len(nr)==4286,'trace','4286 whole call rows')
per_case=Counter();joined=set();env=0
for i,x in enumerate(nr,1):
    equal(set(x),{'kind','n','case','node','site','direction','input','output'},'trace','complete call fields')
    check(x['kind']=='next64' and integer(x['n'],1) and x['n']==i and integer(x['node']) and integer(x['site'],1) and type(x['direction']) is int and x['direction'] in (0,1),'trace','call sequence/types')
    check(type(x['input']) is str and re.fullmatch('[0-9a-f]{16}',x['input']) is not None and type(x['output']) is str and re.fullmatch('[0-9a-f]{16}',x['output']) is not None,'trace','full uint64 word syntax')
    if x['case']=='':
        env+=1;check(i==1 and x['node']==0,'trace','single environment location')
    else:
        check(x['case'] in case_ids,'trace','case membership');per_case[x['case']]+=1
        if x['node']>0:joined.add((x['case'],x['node']))
equal(calls[-1],{'kind':'complete','calls':4286,'native_nodes':3851,'reserved_bytes':512+256*4286+256},'trace','complete call/footer reservation')
check(env==1 and len(joined)==2113,'trace','environment/arithmetic join counts')

math_result,_,math_result_obs=document(A/'saved/saved_reader/RESULT.json')
mutations,_,mutobs=document(A/'saved/saved_reader/MUTATIONS.json',floats=True)
call_result,_,call_result_obs=document(A/'saved/saved_reader/HIA_CALLS_REVIEW.json')
hybrid,_,hybridobs=document(A/'saved/saved_reader/HYBRID_RESULT.json')
check(math_result['passed'] is True and hybrid['passed'] is True and call_result['passed'] is True,'saved','all actual saved statuses')
equal(math_result['operation_counts'],dict(op_counts),'saved','all operation counts')
equal(math_result['native_nodes'],len(nodes),'saved','node total')
equal({k:v['nodes'] for k,v in math_result['positive'].items()},dict(node_counts),'saved','per-case node counts')
equal(math_result['negative'],{x['case']:x['code'] for x in rows if x['kind']=='reject'},'saved','exact 15 rejection codes')
equal({c['id']:c['expected'] for c in cases['cases'] if c['expected']!='ACCEPT'},math_result['negative'],'saved','fixed negative registrations')
check(len(math_result['positive'])==29 and len(math_result['negative'])==15,'saved','29/15 complete cases')
equal(set(math_result['positive']),{x['case'] for x in rows if x['kind']=='result'},'saved','all accepted endpoints represented')
equal(math_result['input_sha256'],wireobs['pin']['sha256'],'saved','math input hash')
equal(math_result['trace_sha256'],mathobs['pin']['sha256'],'saved','math raw hash')
equal(hybrid['original_math_result'],math_result_obs['pin'],'saved','whole original result join')
equal(hybrid['original_mutations'],mutobs['pin'],'saved','whole mutations join')
equal(hybrid['hia_call_review'],call_result_obs['pin'],'saved','whole HIA review join')
equal(hybrid['input_originals'],{'input':wireobs,'cases':readset[str(S/'parent/CASES.json')],'math_trace':mathobs,'call_trace':callobs},'saved','full four original tokens/pins')
for j in [math_result,hybrid,call_result]:
    check(integer(j['new_roots']) and j['new_roots']==0,'scope','saved zero roots')
check(math_result['native_execution_calls']==0 and type(math_result['native_execution_calls']) is int and hybrid['reader_native_calls']==0 and type(hybrid['reader_native_calls']) is int and call_result['reader_native_calls']==0 and type(call_result['reader_native_calls']) is int,'scope','zero reader native calls')
check(hybrid['full_Gplus_HIA'] is False and call_result['full_Gplus_HIA'] is False,'scope','host arithmetic distinction')
equal(call_result['per_case_calls'],{k:per_case[k] for k in case_ids},'saved','44 complete per-case calls')
equal(call_result['native_neighbor_calls'],len(nr),'saved','call count')
equal(call_result['joined_arithmetic_nodes'],len(joined),'saved','joined node count')
equal(call_result['environment_calls'],env,'saved','environment count')
equal(call_result['call_trace_sha256'],callobs['pin']['sha256'],'saved','call SHA')
equal(call_result['call_trace_bytes'],callobs['pin']['bytes'],'saved','call bytes')
equal(hybrid['actual_neighbor_calls'],len(nr),'saved','hybrid calls')
equal(hybrid['native_nodes'],len(nodes),'saved','hybrid node count')
for k,v in [('fixed_positive',29),('fixed_rejections',15),('original_mutations_checked',8)]:equal(hybrid[k],v,'saved',k)
check(len(mutations)==8,'mutation','eight complete base/patch records')
expected_reasons=['JSON_NONINTEGER','NODE_SEQUENCE','GUARD_BINDING','STRICT_FULL_SUPPORT','SQRT_SQUARED','RESULT_WORDS','COMPLETE_EOF','INTEGER']
mutant_pins=[]
for i,m in enumerate(mutations):
    check(m['id'].startswith('M%02d_'%i) and m['expected']==m['observed']==expected_reasons[i],'mutation','registered actual rejection')
    equal(m['base_trace_sha256'],mathobs['pin']['sha256'],'mutation','complete original trace base')
    changed=copy.deepcopy(rows);patch=m['patch'];idx=patch['record']
    check(integer(idx,0,len(changed)-1),'mutation','bounded patch index')
    if patch['operation']=='set':changed[idx][patch['field']]=patch['value']
    else:check(patch['operation']=='delete' and idx==len(changed)-1,'mutation','only final deletion');changed.pop()
    body=b'\n'.join(json.dumps(x,sort_keys=True).encode() for x in changed)+b'\n'
    equal(pin(body),{'bytes':m['whole_mutant_bytes'],'sha256':m['whole_mutant_sha256']},'mutation','lossless whole mutant bytes, no verifier re-run')
    mutant_pins.append({'id':m['id'],'pin':pin(body),'rejection':m['observed']})
summaries=[decode(x) for x in whole(A/'saved/STDOUT.original')[0].splitlines()]
equal(summaries,[{'passed':True,'positive':29,'negative':15,'mutations':8,'native_nodes':3851,'new_roots':0,'native_calls':0},{'hybrid_passed':True,'native_nodes':3851,'neighbor_calls':4286,'result':hybridobs['pin']}],'saved','both full stdout summaries')

old_trace,old_trace_obs=whole(R/'native_donor/source_and_actual/native_actual_v1/STDOUT.original')
check(raw_math==old_trace,'reference','complete new math trace equals prior C/libm trace')
old_admission,_,old_admission_obs=document(R/'native_donor/source_and_actual/ROOT_COMPLETE_ACTUAL.json')

def elf_symbols(raw):
    check(raw[:6]==b'\x7fELF\x02\x01' and struct.unpack_from('<H',raw,18)[0]==62,'elf','ELF64 little x86_64')
    off=struct.unpack_from('<Q',raw,40)[0];entsize,count=struct.unpack_from('<HH',raw,58)
    check(entsize==64 and off+count*64<=len(raw),'elf','complete section table')
    sections=[struct.unpack_from('<IIQQQQIIQQ',raw,off+i*64) for i in range(count)]
    result={}
    for s in sections:
        if s[1] not in (2,11):continue
        check(s[9]==24 and s[5]%24==0,'elf','symbol entry extent')
        strings=sections[s[6]];text=raw[strings[4]:strings[4]+strings[5]]
        for at in range(s[4],s[4]+s[5],24):
            no,info,other,section,value,size=struct.unpack_from('<IBBHQQ',raw,at)
            end=text.find(b'\0',no);check(end>=no,'elf','symbol name EOF')
            name=text[no:end].decode()
            if name:result[name]={'binding':info>>4,'kind':info&15,'section':section,'value':value,'size':size}
    return result
obj=whole(S/'native/NATIVE_OBJECT.o')[0];binary=whole(A/'compile/hybrid_cash_gplus')[0]
osym,bsym=elf_symbols(obj),elf_symbols(binary)
for syms in [osym,bsym]:check('next64' in syms and syms['next64']['section']>0 and syms['next64']['kind']==2,'elf','defined next64 function')
check(all(n not in bsym or bsym[n]['section']!=0 for n in ['nextafter','nextafterf','nextafterl']),'elf','no unresolved host nextafter route')

for p,record in list(readset.items()):
    check(token(Path(p).lstat())==record['token'],'read','all observed original tokens unchanged')
result={'schema':'hepta.hia-next64.hybrid-independent-actual-metadata.v1','passed':True,'decision':'ACTUAL_SAVED_METADATA_CHAIN_VERIFIED','root_final_admission':None,'task':TASK,'source_manifest':MF,'owner':ownerobs['pin'],'plan':planobs['pin'],'root_result':rootobs['pin'],'external_session':16429,'external_exit_code':0,'actual_file_count':len(expected_actual),'source_file_count':len(names),'stage_observations':stage_observations,'native_nodes':3851,'native_neighbor_calls':4286,'joined_arithmetic_nodes':2113,'positive_cases':29,'rejected_cases':15,'mutations':mutant_pins,'prior_C_trace':old_trace_obs['pin'],'prior_C_root_admission':old_admission_obs['pin'],'math_trace_exactly_equal_prior_C':True,'linked_next64_symbol':bsym['next64'],'object_next64_symbol':osym['next64'],'checks_by_group':dict(checks),'readset':readset,'mathematical_recomputation':False,'candidate_imports':0,'native_calls_by_peer':0,'new_roots_by_peer':0,'H_calls':0,'Git_calls':0,'limitations':['This peer rechecks whole original metadata, saved structure, counts and lossless base/patch bytes; it does not rerun numerical verification.','External evidence is the preserved root exec request/start/terminal envelope; it is not an independent scheduler attestation.','The C/libm arithmetic and sqrt remain host; only next-neighbor selections are HIA.','Observed source/tool tokens bind this current readback; restored historical donor bytes are not assigned their old filesystem tokens.']}
raw=(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
with (HERE/'VERIFICATION.json').open('xb') as f:f.write(raw)
print(json.dumps({'passed':True,'verification':pin(raw),'actual_files':len(expected_actual),'source_files':len(names),'readset_files':len(readset),'checks_by_group':dict(checks),'stage_elapsed_ns':{k:v['elapsed_ns'] for k,v in stage_observations.items()},'native_nodes':3851,'HIA_calls':4286,'joint_nodes':2113,'mathematical_recomputation':False},sort_keys=True))
