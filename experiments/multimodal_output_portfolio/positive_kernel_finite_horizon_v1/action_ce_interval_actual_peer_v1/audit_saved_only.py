"""Independent saved-byte / typed / rational-endpoint audit.

No candidate import, transcendental/CE evaluation, series summation, model,
native call, remote request, Rust, qualification replay, or Git operation.
"""
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
from pathlib import Path
import ast, hashlib, json, os, re, zipfile, zlib

BASE=Path('/workspace/scratch/29c21622cfa1')
ROOT=BASE/'root_action_ce_interval_v1'; ACT=ROOT/'actual_v1'
PEER=BASE/'ndu_action_ce_interval_source_peer_v1'
OUT=BASE/'runtime_hia_action_ce_interval_actual_peer_v1'
MF='0bce9d76847fd810a005740ba2f69926d0ff3ee7af0963db75e288205b1f158b'
ZIP='419bfb1e028b448ffc5a96889b87ff9dffc9e55904d9b60089fa51e4dabe9f98'
READ={}; CHECKS=[]; INTERVALS=[]; TAGS=Counter(); SEMANTICS=[]

def sha(b):return hashlib.sha256(b).hexdigest()
def ck(name,ok,kind='identity'):
    CHECKS.append({'name':name,'passed':bool(ok),'kind':kind})
    if not ok:raise AssertionError(name)
def read(p):
    b=p.read_bytes(); ck('read_bound:'+str(p),len(b)<=1048576); READ[str(p)]=b; return b
def pairs(a):
    d={}
    for k,v in a:
        if k in d:raise ValueError('duplicate JSON key')
        d[k]=v
    return d
def parse(b):return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda s:(_ for _ in ()).throw(ValueError(s)))
def load(p):return parse(read(p))
def pin(p):
    b=READ.get(str(p))
    if b is None:b=read(p)
    return {'path':str(p),'bytes':len(b),'sha256':sha(b)}
def fr(q):return [str(q.numerator),str(q.denominator)]
@dataclass(frozen=True)
class Interval:
    lo:F
    hi:F
@dataclass(frozen=True)
class RejectedFloat:
    word:str
def enc(v):
    if type(v) is F:return {'$fraction':fr(v)}
    if type(v) is Interval:return {'$interval':[enc(v.lo),enc(v.hi)]}
    if type(v) is RejectedFloat:return {'$rejected_float_binary64':v.word}
    if type(v) is tuple:return {'$tuple':[enc(x) for x in v]}
    if type(v) is list:return [enc(x) for x in v]
    if type(v) is dict:return {k:enc(x) for k,x in v.items()}
    if v is None or type(v) in (str,int,bool):return v
    raise TypeError(type(v).__name__)
def dec(v,path,depth=0):
    if depth>48:raise ValueError('depth bound')
    if type(v) is dict:
        if '$fraction' in v:
            if set(v)!={'$fraction'} or type(v['$fraction']) is not list or len(v['$fraction'])!=2:raise ValueError('fraction tag')
            n,d=v['$fraction']
            if type(n) is not str or type(d) is not str or not re.fullmatch('-?(0|[1-9][0-9]*)',n) or not re.fullmatch('[1-9][0-9]*',d):raise ValueError('fraction strings')
            q=F(int(n),int(d));bits=max(abs(int(n)).bit_length(),int(d).bit_length())
            if fr(q)!=[n,d] or bits>4096:raise ValueError('noncanonical or oversized fraction')
            TAGS['fraction_occurrences']+=1;TAGS['max_fraction_word_bits']=max(TAGS['max_fraction_word_bits'],bits);return q
        if '$interval' in v:
            if set(v)!={'$interval'} or type(v['$interval']) is not list or len(v['$interval'])!=2:raise ValueError('interval tag')
            lo,hi=(dec(x,path+f'.endpoint{i}',depth+1) for i,x in enumerate(v['$interval']))
            if type(lo) is not F or type(hi) is not F or lo>hi:raise ValueError('interval order/type')
            TAGS['interval_occurrences']+=1;INTERVALS.append({'location':path,'lo':fr(lo),'hi':fr(hi),'width':fr(hi-lo)});return Interval(lo,hi)
        if '$tuple' in v:
            if set(v)!={'$tuple'} or type(v['$tuple']) is not list:raise ValueError('tuple tag')
            TAGS['tuple_occurrences']+=1;return tuple(dec(x,path+f'[{i}]',depth+1) for i,x in enumerate(v['$tuple']))
        if '$rejected_float_binary64' in v:
            s=v['$rejected_float_binary64']
            if set(v)!={'$rejected_float_binary64'} or type(s) is not str or not re.fullmatch('[0-9a-f]{16}',s):raise ValueError('float tag')
            TAGS['rejected_float_words']+=1;return RejectedFloat(s)
        if not all(type(k) is str and not k.startswith('$') for k in v):raise ValueError('map keys')
        return {k:dec(x,path+'.'+k,depth+1) for k,x in v.items()}
    if v is not None and type(v) not in (str,int,bool):raise ValueError('untagged scalar/list')
    return v
def put(name,v):
    b=(json.dumps(enc(v),sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode();p=OUT/name
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    assert p.read_bytes()==b
    return {'path':str(p),'bytes':len(b),'sha256':sha(b)}
def eqi(name,i,lo,hi):ck(name,type(i) is Interval and i.lo==lo and i.hi==hi,'saved_endpoint_identity')
def exact(i,x):return i.lo==x==i.hi
def inside(i,x):return i.lo<=x<=i.hi
def overlap(a,b,s=F()):return max(a.lo,b.lo-s)<=min(a.hi,b.hi-s)
def sem(name,ok):
    ck(name,ok,'original_check_reverified_from_saved_values');SEMANTICS.append({'label':name,'passed':bool(ok)})

def lse(cid,name,s,terms):
    p=f'call{cid}.{name}'
    ck(p+'.fields',set(s)=={'terms','shift','shifted_exp_intervals','positive_sum_interval','log_positive_sum_interval','result'},'structure')
    ck(p+'.terms_shift_span',s['terms']==terms and s['shift']==max(terms) and max(terms)-min(terms)<=64,'saved_endpoint_identity')
    ex=s['shifted_exp_intervals'];ck(p+'.count',type(ex) is tuple and len(ex)==len(terms),'structure')
    for j,(t,i) in enumerate(zip(terms,ex)):
        ck(p+f'.exp{j}.positive_and_grid',0<i.lo<=i.hi<=1 and (i.lo*(1<<192)).denominator==(i.hi*(1<<192)).denominator==1,'saved_endpoint_identity')
        if t==s['shift']:ck(p+f'.exp{j}.zero_argument',exact(i,F(1)),'saved_endpoint_identity')
    total=s['positive_sum_interval'];log=s['log_positive_sum_interval']
    eqi(p+'.sum_saved_endpoints',total,sum((i.lo for i in ex),F()),sum((i.hi for i in ex),F()))
    ck(p+'.sum_ge1_log_nonnegative',total.lo>=1 and log.lo>=0,'saved_endpoint_identity')
    ck(p+'.saved_log_grid',(log.lo*(1<<192)).denominator==(log.hi*(1<<192)).denominator==1,'saved_endpoint_identity')
    eqi(p+'.shift_plus_saved_log',s['result'],s['shift']+log.lo,s['shift']+log.hi)
    if len(terms)==1:ck(p+'.singleton',exact(total,F(1)) and exact(log,F()) and exact(s['result'],terms[0]),'saved_endpoint_identity')

def ce_links(cid,intent,r):
    p=f'call{cid}.CE';kw=intent['kwargs']
    for key in ('values','log_masses','errors','allowed'):ck(p+'.input_'+key,r[key]==kw[key],'structure')
    q,logs,e,allowed=(r[k] for k in ('values','log_masses','errors','allowed'));a=tuple(i for i,x in enumerate(logs) if x is not None)
    ck(p+'.shape_support',len(q)==len(logs)==len(e)==len(allowed)==5 and r['support']==tuple(x is not None for x in logs) and r['active_indices']==a and all(allowed[i] for i in a),'structure')
    ck(p+'.profile',r['schema']=='ndu.b2.action-ce.rational-interval.v1' and r['eta']==4 and r['round_bits']==192 and r['series_terms']==64,'structure')
    ck(p+'.scope',r['policy_fixed_in_value_comparison'] is True and all(r[k] is False for k in ('physical_action_error_premises_verified','production_IEEE_graph_error_verified','new_model_target_or_policy_inference')),'structure')
    t={'mass':tuple(logs[i] for i in a),'center':tuple(logs[i]-4*q[i] for i in a),'lower_box':tuple(logs[i]-4*(q[i]-e[i]) for i in a),'upper_box':tuple(logs[i]-4*(q[i]+e[i]) for i in a)}
    ck(p+'.four_LSE',set(r['calculation'])==set(t),'structure')
    for k in t:lse(cid,k,r['calculation'][k],t[k])
    L,A,Am,Ap=(r['calculation'][k]['result'] for k in ('mass','center','lower_box','upper_box'))
    eqi(p+'.raw_from_A',r['raw_ce'],-A.hi/4,-A.lo/4);eqi(p+'.offset_from_L',r['raw_log_mass_offset'],L.lo/4,L.hi/4)
    eqi(p+'.normalized_from_saved',r['normalized_ce'],max((L.lo-A.hi)/4,min(q[i] for i in a)),min((L.hi-A.lo)/4,max(q[i] for i in a)))
    c=r['normalized_ce'];top=max(q[i] for i in range(5) if allowed[i])
    eqi(p+'.gap_from_saved',r['policy_gap'],max(top-c.hi,F()),min(top-c.lo,top-min(q[i] for i in a)))
    eqi(p+'.M_from_saved',r['posterior_error_envelope'],max((Am.lo-A.hi)/4,min(e[i] for i in a)),min((Am.hi-A.lo)/4,max(e[i] for i in a)))
    eqi(p+'.lower_box_from_saved',r['normalized_ce_at_lower_box'],max((L.lo-Am.hi)/4,min(q[i]-e[i] for i in a)),min((L.hi-Am.lo)/4,max(q[i]-e[i] for i in a)))
    eqi(p+'.upper_box_from_saved',r['normalized_ce_at_upper_box'],max((L.lo-Ap.hi)/4,min(q[i]+e[i] for i in a)),min((L.hi-Ap.lo)/4,max(q[i]+e[i] for i in a)))
    w=r['center_posterior_weights'];tot=r['calculation']['center']['positive_sum_interval'];ex=r['calculation']['center']['shifted_exp_intervals']
    ck(p+'.posterior_shape',len(w)==len(a),'structure')
    for j,(v,x) in enumerate(zip(w,ex)):eqi(p+f'.posterior{j}_saved_ratio',v,x.lo/tot.hi,x.hi/tot.lo)
    ck(p+'.posterior_sum_contains_one',sum((x.lo for x in w),F())<=1<=sum((x.hi for x in w),F()),'saved_endpoint_identity')

def main():
    mf=load(ROOT/'SOURCE_MANIFEST.json');ck('fixed_manifest',sha(READ[str(ROOT/'SOURCE_MANIFEST.json')])==MF)
    for n,p in mf['files'].items():
        b=read(ROOT/n);ck('source:'+n,len(b)==p['bytes'] and sha(b)==p['sha256'])
        if n.endswith('.py'):ast.parse(b,filename=str(ROOT/n))
    read(ROOT/'SOURCE_ONLY_STATUS.json')
    for n in ('HANDOFF.json','INDEX.json','INDEPENDENT_REVIEW.json','IDENTITY_CHECKS.json','REVIEW_ZH.md'):read(PEER/n)
    peer=parse(READ[str(PEER/'HANDOFF.json')]);ck('peer_same_manifest',peer['source_manifest_sha256']==MF)
    for k in ('identities','index','record','review'):
        d=peer[k];b=READ[d['path']];ck('peer:'+k,len(b)==d['bytes'] and sha(b)==d['sha256'])
    ck('inherited_bounds_original',read(BASE/'repo_audit_b2_action_ce_finite_horizon_v1/source/action_ce_error_bounds.py')==READ[str(ROOT/'source/action_ce_error_bounds.py')])
    zbytes=read(ROOT/'ACTUAL.original.zip');ck('fixed_actual_zip',len(zbytes)==10910 and sha(zbytes)==ZIP)
    rb=load(ROOT/'ARCHIVE_READBACK.json');pins={x['path']:x for x in rb['members']};ar=[]
    ck('archive_saved_pin',rb['archive']=={'bytes':10910,'sha256':ZIP})
    with zipfile.ZipFile(ROOT/'ACTUAL.original.zip') as z:
        infos=z.infolist();names=[i.filename for i in infos]
        ck('10_exact_unique_members',len(infos)==len(set(names))==10 and set(names)==set(pins))
        for i in infos:
            n=i.filename;ck('safe_member:'+n,'/' not in n and '\\' not in n and not i.is_dir() and i.file_size<=1048576)
            chunks=[];h=hashlib.sha256();crc=0;size=0
            with z.open(i) as f:
                while True:
                    b=f.read(65536)
                    if not b:break
                    chunks.append(b);h.update(b);crc=zlib.crc32(b,crc);size+=len(b)
                    if size>1048576:raise ValueError('archive member bound')
            b=b''.join(chunks);orig=read(ACT/n);p=pins[n]
            ck('full_member_SHA_CRC_EOF_bytes:'+n,size==i.file_size==p['bytes'] and h.hexdigest()==p['sha256'] and crc==i.CRC and b==orig)
            ar.append({'name':n,'bytes':size,'sha256':h.hexdigest(),'CRC32':f'{crc:08x}','EOF_read':True,'original_equal':True})
    ck('exact_expanded_actual_inventory',set(p.name for p in ACT.iterdir() if p.is_file())==set(pins))
    actual={n:parse(READ[str(ACT/n)]) for n in pins if n.endswith('.json')}
    ck('before_after_frozen',actual['SOURCE_BEFORE.json']==actual['SOURCE_AFTER.json']==mf['files'])
    ck('original_manifest_same_bytes',READ[str(ACT/'MANIFEST.original.json')]==READ[str(ROOT/'SOURCE_MANIFEST.json')])
    process=actual['PROCESS.json'];request=actual['REQUEST.json'];result=actual['RESULT.json']
    so,se=READ[str(ACT/'STDOUT.original')],READ[str(ACT/'STDERR.original')]
    ck('complete_child_terminal_and_streams',process['exit_code']==0 and process['timed_out'] is False and process['stdout_bytes']==len(so)==50 and process['stderr_bytes']==len(se)==0)
    ck('exact_stdout',so==b'{"status": "completed", "groups": 7, "calls": 25}\n')
    ck('original_request',request['argv'][1:]==['-I','-B',str(ROOT/'source/experiment.py'),str(ACT)] and request['cwd']==str(ACT) and request['retry'] is False)
    ck('child_resources',0<process['wall_seconds']<request['wall_timeout_seconds']==55 and process['child_user_seconds']+process['child_system_seconds']<request['cpu_soft_seconds']==40 and request['cpu_hard_seconds']==45 and process['max_rss_kib_linux']*1024<request['address_space_limit_bytes']==536870912)
    ck('outer_process_agrees',rb['process']==process and rb['source_unchanged'] is True)
    lines=READ[str(ACT/'CALLS.jsonl')].splitlines(keepends=True);ck('125_full_LF_rows',len(lines)==125 and all(b.endswith(b'\n') for b in lines))
    intents={};returns={};errors={};ordinary=[];ledger=[];offset=0;pending=None
    for ln,b in enumerate(lines,1):
        e=parse(b);v=dec(e,f'line{ln}');ck(f'line{ln}.typed_roundtrip',enc(v)==e,'typed')
        ck(f'line{ln}.original_canonical_JSON',b==(json.dumps(e,sort_keys=True,separators=(',',':'))+'\n').encode())
        k=v['kind'];ledger.append({'line':ln,'offset':offset,'bytes':len(b),'sha256':sha(b),'kind':k,'call':e.get('call'),'label':e.get('label')});offset+=len(b)
        if k=='intent':
            ck(f'call{v["call"]}.intent',pending is None and v['call']==len(intents)+1,'lifecycle');pending=v['call'];intents[pending]=v
        elif k=='return':
            ck(f'call{v["call"]}.return',pending==v['call'] and intents[pending]['expected_exception'] is None,'lifecycle');returns[pending]=v['value'];pending=None
        elif k=='exception':
            ck(f'call{v["call"]}.exception',pending==v['call'] and v['exception_type']==intents[pending]['expected_exception'],'lifecycle');errors[pending]=v;pending=None
        else:
            ck(f'line{ln}.check',k=='check' and pending is None and set(v)=={'kind','label','passed'} and v['passed'] is True,'lifecycle');ordinary.append({'label':v['label'],'passed':v['passed']})
    ck('closed_25_17_8_75',pending is None and len(intents)==25 and set(returns)==set(range(1,18)) and set(errors)==set(range(18,26)) and len(ordinary)==75,'lifecycle')
    ck('CHECKS_equals_all_journal_checks',ordinary==actual['CHECKS.json'],'lifecycle')
    ck('RESULT_counts_not_only_evidence',result['api_call_attempts']==len(intents) and result['check_count']==len(ordinary) and result['completed_fixed_groups']==[f'C{i:02d}' for i in range(1,8)] and result['all_checks_passed'] is True,'lifecycle')
    ck('qualification_scope',result['qualification_runs']==1 and result['scientific_experiments']==result['model_calls']==result['target_reads']==result['native_calls']==0 and all(result[k] is False for k in ('real_B2_capture_values_evaluated','production_IEEE_graph_qualified','physical_uniform_errors_established')),'lifecycle')
    for cid in (1,3,5,6,7,9,10):ce_links(cid,intents[cid],returns[cid])
    width=semantic_checks(intents,returns,errors)
    ck('75_saved_checks_independently_reverified_same_order',ordinary==SEMANTICS,'semantic_summary')
    ck('all_originals_unchanged_after_audit',all(Path(n).read_bytes()==b for n,b in READ.items()))
    put('READ_LIST.json',{'files':[{'path':n,'bytes':len(b),'sha256':sha(b)} for n,b in sorted(READ.items())],
        'full_reads':'four Python sources, theory/protocol and complete prior source peer; all 125 raw lines, all 17 typed returns, 8 exceptions and all 10 actual files',
        'no_candidate_import_or_transcendental_reexecution':True})
    put('ARCHIVE_CHECKS.json',{'archive':pin(ROOT/'ACTUAL.original.zip'),'all_members_full_SHA_CRC_EOF':True,'members':ar})
    put('CALL_LEDGER.json',{'source':pin(ACT/'CALLS.jsonl'),'all_125_rows':ledger,'kind_counts':dict(Counter(x['kind'] for x in ledger)),'all_25_pairs_closed':True})
    put('COMPLETE_TYPED_RETURNS.json',{'returns':[{'call':i,'label':intents[i]['label'],'value':returns[i]} for i in returns],
        'intents':[intents[i] for i in intents],'exceptions':[errors[i] for i in errors],'all_records_lossless_roundtrip':True,'tag_counts':dict(TAGS)})
    put('INTERVAL_ENDPOINTS.json',{'all_occurrences':INTERVALS,'major_49_widths':width,'maximum_major_width':max(x['width'] for x in width),
        'meaning':'saved endpoint identities only; exp/log enclosure theorem from reviewed source, not a new oracle','exp_log_CE_recomputed':False})
    put('CHECKS.json',{'checks':CHECKS,'kind_counts':dict(Counter(x['kind'] for x in CHECKS)),'original_75_checks':SEMANTICS,'passed':True})
    p=put('RESULT.json',{'schema':'ndu.action-ce.actual-peer.result.v1','passed':True,'source_manifest':pin(ROOT/'SOURCE_MANIFEST.json'),'archive':pin(ROOT/'ACTUAL.original.zip'),
        'saved_child_actual':process,'original_budget':request,'groups':7,'API_attempts':25,'typed_returns':17,'expected_exceptions':8,'journal_rows':125,'ordinary_original_checks':75,
        'major_width_gates':49,'saved_interval_occurrences':TAGS['interval_occurrences'],'readback_checks':len(CHECKS),
        'scientific_experiments':0,'new_qualification_runs':0,'new_candidate_imports_or_exp_log_CE_evaluations':0,'new_model_target_native_remote_Rust_Git':0,
        'physical_B2_or_full_IEEE_qualification':False,'originals_unchanged':True,'blocking_findings':[],
        'resource_scope':'55wall/40-45CPU/512MiB apply to child, not outer archive work',
        'retention_scope':'complete returned API graphs and exceptions; no claim for interrupted inner locals or directory crash durability'})
    print(json.dumps({'passed':True,'result':p,'checks':len(CHECKS),'tag_counts':dict(TAGS),'maximum_major_width':fr(max(x['width'] for x in width))},sort_keys=True))

# The following function is only saved-endpoint arithmetic, never candidate CE.
def semantic_checks(intents,r,errors):
    labels=['C01.singleton_stop','C01.singleton_reference_bound','C02.five_equal_values_raw_mass','C02.log_five_reference','C03.fixed_log_ideal_softmax','C03.fixed_policy_value_translation','C04.stop_support_full_menu','C04.action_CE_bound_bridge','C05.negative_mass_offset','C06.small_positive_support','C07.decode.3fe0000000000000','C07.decode.8000000000000000','C07.decode.0000000000000001','C07.log_half','C07.log_two','C07.exp_one','C07.exp_minus_one','C07.reject_nonfinite.7ff0000000000000','C07.reject_nonfinite.7ff8000000000000','C07.reject_float','C07.reject_exp_domain','C07.reject_log_zero','C07.reject_empty_support','C07.reject_infeasible_support','C07.reject_LSE_span']
    ck('fixed_25_API_labels',[intents[i]['label'] for i in range(1,26)]==labels,'predeclared_matrix')
    zero=(F(),)*5;all5=(True,)*5;stop=(True,False,False,False,False)
    q3=(F(-1,4),F(),F(1,4),F(1,2),F(3,4));l3=tuple(4*x for x in q3);e3=tuple(F(k,20) for k in range(5))
    fixtures={1:((F(3,10),)+zero[1:],(F(),None,None,None,None),(F(1,5),)+zero[1:],stop),
        3:((F(3,8),)*5,zero,(F(1,7),)*5,all5),5:(q3,l3,e3,all5),6:(tuple(x+F(7,16) for x in q3),l3,e3,all5),
        7:((F(),F(1),F(),F(),F()),(F(),None,None,None,None),zero,all5),
        9:((F(1,5),)+zero[1:],(F(-2),None,None,None,None),zero,stop),10:(zero,(F(-60),F(),None,None,None),(F(1),)+zero[1:],all5)}
    for i,f in fixtures.items():
        ck(f'call{i}.frozen_fixture',tuple(intents[i]['kwargs'][k] for k in ('values','log_masses','errors','allowed'))==f and intents[i]['function']=='action_ce_intervals' and intents[i]['args']==(),'predeclared_matrix')
    for i in (2,8):
        k=intents[i]['kwargs'];v=r[i];R=k['critic_residual'];g=k['policy_gap_upper'];c=k['common_fee_error']
        es=max(x for x,a in zip(k['action_error_star'],k['allowed']) if a);ep=max(x for x,a in zip(k['action_error_policy'],k['support']) if a)
        values={'optimal_action_error':es,'policy_action_error':ep,'optimal_value_error':R+es+c,
            'frozen_policy_value_error':R+g+ep+c,'symmetric_regret_upper':2*R+g+es+ep+2*c,
            'direct_regret_upper':F() if k['allowed']==stop else g+es+ep}
        for n,x in values.items():ck(f'call{i}.node_saved_{n}',v[n]==x,'saved_endpoint_identity')
        ck(f'call{i}.node_scope',v['analytical_premises_verified_here'] is False and v['raw_log_mass_or_IEEE_error_verified_here'] is False and v['current_scalar_residual_used_in_direct_bound'] is False and v['same_true_common_fee_cancels_in_direct_bound'] is True,'structure')
    c1,c1b,c2,ln5,c3,c3s,c4,c4b,c5,c6=(r[i] for i in range(1,11))
    sem('C01.normalized_and_raw_exact',exact(c1['normalized_ce'],F(3,10)) and exact(c1['raw_ce'],F(3,10)))
    sem('C01.gap_zero_error_exact',exact(c1['policy_gap'],F()) and exact(c1['posterior_error_envelope'],F(1,5)))
    sem('C01.same_stop_true_regret_zero',c1b['direct_regret_upper']==0)
    sem('C02.normalized_constant',exact(c2['normalized_ce'],F(3,8)))
    sem('C02.raw_mass_offset_retained',c2['raw_log_mass_offset'].lo>0 and c2['raw_ce'].hi<F(3,8))
    sem('C02.raw_identity',c2['raw_ce'].lo+c2['raw_log_mass_offset'].lo<=F(3,8)<=c2['raw_ce'].hi+c2['raw_log_mass_offset'].hi)
    sem('C02.uniform_error_exact',exact(c2['posterior_error_envelope'],F(1,7)))
    ck('C02.saved_LSE_log5_equal_saved_direct_log5',c2['calculation']['mass']['result']==ln5,'saved_endpoint_identity')
    sem('C03.center_posterior_uniform',all(inside(x,F(1,5)) for x in c3['center_posterior_weights']))
    sem('C03.policy_gap_strict_positive',c3['policy_gap'].lo>0)
    sem('C03.gap_below_log_five_over_four',c3['policy_gap'].hi<ln5.lo/4)
    sem('C03.nonuniform_box_Jensen_strict',F(1,10)<c3['posterior_error_envelope'].lo and c3['posterior_error_envelope'].hi<F(1,5))
    sem('C03.logs_unchanged',c3s['log_masses']==c3['log_masses'])
    sem('C03.CE_translation',overlap(c3['normalized_ce'],c3s['normalized_ce'],F(7,16)))
    sem('C03.gap_and_envelope_translation_invariant',overlap(c3['policy_gap'],c3s['policy_gap']) and overlap(c3['posterior_error_envelope'],c3s['posterior_error_envelope']))
    sem('C04.opportunity_gap_exact_one',exact(c4['policy_gap'],F(1)))
    sem('C04.optimal_future_kept_policy_future_removed',c4b['optimal_action_error']==F(1,5) and c4b['policy_action_error']==F(1,100) and c4b['direct_regret_upper']==F(121,100))
    sem('C04.current_residual_and_common_fee_cancel',c4b['symmetric_regret_upper']-c4b['direct_regret_upper']==F(703,50))
    sem('C05.normalized_value_unchanged',exact(c5['normalized_ce'],F(1,5)))
    sem('C05.raw_shift_is_not_policy_gain',exact(c5['raw_log_mass_offset'],F(-1,2)) and exact(c5['raw_ce'],F(7,10)) and exact(c5['policy_gap'],F()))
    sem('C06.small_weight_strict_positive',0<c6['center_posterior_weights'][0].lo and c6['center_posterior_weights'][0].hi<F(1,10**20))
    sem('C06.small_nonzero_error_not_rounded_away',0<c6['posterior_error_envelope'].lo and c6['posterior_error_envelope'].hi<F(1,10**20))
    sem('C06.normalized_zero_value',exact(c6['normalized_ce'],F()))
    terms=c6['calculation']['upper_box']['terms'];ck('C06_actual_upper_box_span64',max(terms)-min(terms)==64,'saved_endpoint_identity')
    sem('C07.exact_words',tuple(r[i] for i in (11,12,13))==(F(1,2),F(),F(1,1<<1074)))
    for i in (11,12,13):
        bits=int(intents[i]['args'][0],16);sign=-1 if bits>>63 else 1;expo=(bits>>52)&2047;mant=bits&((1<<52)-1)
        if expo==0:num,power=mant,-1074
        else:num,power=(1<<52)|mant,expo-1023-52
        decoded=F(sign*num)*(F(1<<power) if power>=0 else F(1,1<<(-power)))
        ck(f'call{i}.integer_word_decode',r[i]==decoded,'saved_endpoint_identity')
    lh,l2,pos,neg=(r[i] for i in (14,15,16,17))
    sem('C07.negative_k_log_identity',lh.lo+l2.lo<=0<=lh.hi+l2.hi)
    ck('C07_exact_signed_saved_log_relation',lh.lo==-l2.hi and lh.hi==-l2.lo,'saved_endpoint_identity')
    sem('C07.positive_inverse_identity',pos.lo*neg.lo<=1<=pos.hi*neg.hi)
    sem('C07.elementary_exp_bounds',F(8,3)<pos.lo<pos.hi<F(11,4))
    a=(1/pos.hi)*(1<<192);b=(1/pos.lo)*(1<<192)
    eqi('C07_saved_reciprocal_outward_identity',neg,F(a.numerator//a.denominator,1<<192),F(-((-b.numerator)//b.denominator),1<<192))
    for i in (18,19):ck(f'call{i}.nonfinite_word_rejection',(int(intents[i]['args'][0],16)>>52)&2047==2047 and errors[i]['message']=='finite binary64 words only','expected_exception')
    ck('call20.float_original_word',intents[20]['args']==(RejectedFloat('3fe0000000000000'),) and errors[20]['message']=='exponent must be an exact Fraction','expected_exception')
    ck('call21.exp_domain_rejection',intents[21]['args']==(F(65),) and errors[21]['message']=='exponent outside the declared [-64,64] domain','expected_exception')
    ck('call22.log_zero_rejection',intents[22]['args']==(F(),) and errors[22]['message']=='logarithm requires an exact positive rational','expected_exception')
    ck('call23.empty_support',intents[23]['kwargs']['log_masses']==(None,)*5 and errors[23]['message']=='nonempty policy support must be feasible','expected_exception')
    ck('call24.infeasible_support',intents[24]['kwargs']['allowed']==stop and intents[24]['kwargs']['log_masses']==zero and errors[24]['message']=='nonempty policy support must be feasible','expected_exception')
    ck('call25.LSE_span_rejection',intents[25]['args']==((F(),F(-65)),) and errors[25]['message']=='logsumexp span exceeds the declared 64 bound','expected_exception')
    fields=('normalized_ce','raw_ce','raw_log_mass_offset','policy_gap','posterior_error_envelope','normalized_ce_at_lower_box','normalized_ce_at_upper_box');widths=[]
    for name,v in (('C01',c1),('C02',c2),('C03',c3),('C03shift',c3s),('C04',c4),('C05',c5),('C06',c6)):
        for f in fields:
            w=v[f].hi-v[f].lo;label=name+'.width.'+f
            sem(label,w<F(1,1<<120));widths.append({'label':label,'interval':v[f],'width':w,'threshold':F(1,1<<120)})
    return widths

if __name__=='__main__':
    try:main()
    except BaseException as e:
        put('AUDIT_FAILURE.original.json',{'type':type(e).__name__,'message':str(e),'completed_checks':CHECKS,'candidate_calls':0})
        raise
