"""Read-only posterior with scalar argmax and saved-value residuals, no Actor/DP."""
from pathlib import Path
import gzip,hashlib,json,math,os,resource,struct,sys,time,traceback,zipfile
from fractions import Fraction as F
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from independent_value_checks import need,check_law,residual,pair_values,matrix
from independent_summary import summarize,LAWS,PAIRS,pairkey
ARMS=('baseline','direct','bp')
NONB=tuple(range(4))+tuple(range(8,50))
KEY='wsp4f65-b49-fixed177-saved-posterior-review-20261221-v2'
C={k:0 for k in ['file_hash_checks','law_scalar_decodes','all_action_edges_checked','law_graphs_checked',
    'terminal_value_equalities','continuation_value_equalities','weighted_saved_value_terms','value_rows_verified',
    'paired_fraction_differences','saved_argmax_rows','nonB_word_comparisons','forward_finite_words',
    'H48_rows','H48_finite_words','completed_worlds','fresh_Actor_calls','fresh_DP_passes','new_model_JSON_parses']}

def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def same(a,b,m):need(canonical(a)==canonical(b),m)
def readpin(pin,base=None):
    path=Path(pin.get('path',pin.get('name')))
    if base is not None:need(not path.is_absolute() and '..' not in path.parts,'contained evidence');path=base/path
    raw=path.read_bytes();need(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'],'complete pin '+str(path));C['file_hash_checks']+=1
    return raw
def save(out,name,value):
    raw=canonical(value)+b'\n'
    with (out/name).open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    fd=os.open(out,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
def append(out,value):
    with (out/'PROGRESS.jsonl').open('ab') as f:f.write(canonical(value)+b'\n');f.flush();os.fsync(f.fileno())

def forward_records(worker,report,world):
    n=report['states'];raws={};actions={};word_rows={}
    masks=world['masks']
    need(len(masks)==n and all(len(row)==6 and all(type(v) is bool for v in row) and any(row) for row in masks),'complete legal masks')
    for arm in ARMS:
        item=report['forward'][arm];need(item['rows']==n and item['record_bytes']==400 and item['uncompressed_bytes']==400*n,'complete forward metadata')
        raw=gzip.decompress(readpin(item,worker));need(len(raw)==400*n,'complete50 raw extent');raws[arm]=raw
        words=list(struct.iter_unpack('<50Q',raw));word_rows[arm]=words
        aa=readpin(report['actions'][arm],worker);need(len(aa)==n,'complete stored actions')
        actions[arm]=list(aa)
        for i,row in enumerate(words):
            need(all((w>>52)&2047!=2047 for w in row),'finite saved50 words');C['forward_finite_words']+=50
            q=struct.unpack_from('<6d',raw,i*400);selected=None;highest=None
            for a in range(6):
                if masks[i][a] and (selected is None or q[a]>highest):selected,highest=a,q[a]
            need(aa[i]==selected,'independent first legal maximum');C['saved_argmax_rows']+=1
        if arm!='baseline':
            for left,right in zip(words,word_rows['baseline']):
                for j in NONB:need(left[j]==right[j],'all nonB words same');C['nonB_word_comparisons']+=1
    h=report['baseline_H48'];need(h['rows']==n and h['record_bytes']==384 and h['uncompressed_bytes']==384*n,'H48 metadata')
    raw=gzip.decompress(readpin(h,worker));need(len(raw)==384*n,'same-call H48 complete extent')
    for row in struct.iter_unpack('<48d',raw):
        need(all(math.isfinite(v) and -1<=v<=1 for v in row),'finite retained tanh output range')
        C['H48_rows']+=1;C['H48_finite_words']+=48
    return actions

def case_check(worker,report,case,world,ordinal):
    n=case['states'];group='/'.join(case[k] for k in ['cohort','source_group','stratum'])
    need(report['ordinal']==ordinal and report['case_id']==case['case_id'] and report['states']==n
        and report['root']==case['root']==world['root'] and report['source_group_key']==group,'all row/case/group identities')
    same(report['world_input'],case['world'],'original world pin')
    need(len(world['states'])==n and set(world['raw_laws'])==set(LAWS),'complete original world')
    actions=forward_records(worker,report,world)
    changes={pairkey(a,b):matrix(actions[a],actions[b]) for a,b in PAIRS}
    same(changes,report['action_changes'],'all pair action matrices')
    checked_values={}
    for law in LAWS:
        rewards,rows=check_law(world['raw_laws'][law],world['states'],world['masks'],C)
        values={}
        for arm in ARMS:
            saved=json.loads(gzip.decompress(readpin(report['value_artifacts'][law][arm],worker)))
            need(saved['case_id']==case['case_id'] and saved['arm']==arm and saved['law']==law
                and saved['root']==case['root'] and len(saved['values_exact'])==n,'stored complete value identity')
            vv=[F(v) for v in saved['values_exact']]
            need(all(str(v)==s for v,s in zip(vv,saved['values_exact'])),'canonical exact values')
            values[arm]=vv;residual(vv,actions[arm],rewards,rows,C)
        checked_values[law]={'roots_exact':{a:str(values[a][case['root']]) for a in ARMS},
            'pairs':{pairkey(a,b):pair_values(values[a],values[b],case['root'],C) for a,b in PAIRS}}
    same(checked_values,report['values'],'every root/state delta and first worst/best index')
    individual=json.loads((worker/('cases/%03d_%s/CASE_SUMMARY.json'%(ordinal,case['case_id']))).read_bytes())
    same(individual,report,'individual and whole case summaries')
    return {'ordinal':ordinal,'case_id':case['case_id'],'states':n,'source_group_key':group,
        'values':checked_values,'action_changes':changes}

def initial_checks(p,author):
    expected_pin=p['scientific_protocol'];parent=json.loads(readpin(p['parent_result']))
    worker=json.loads(readpin(p['worker_result']));entry=json.loads(readpin(p['entry_result']))
    need(parent['scientific_completed'] is True and parent['input_source_bytes_unchanged'] is True
        and parent['errors']==[] and parent['terminal_admission']['passed'] is True,'parent full completion')
    t=parent['terminal'];need(t['reaped'] is True and type(t['exit_code']) is int and t['exit_code']==0
        and t['timed_out'] is False and t['error'] is None,'actual normal reap')
    for x in [parent,worker,entry]:
        same(x['protocol'],expected_pin,'all terminals exact protocol')
        need(x['scientific_key']==author['scientific_key'] and x['scientific_completed'] is True,'one scientific key')
    same(parent['worker_counts'],worker['counts'],'parent worker counts')
    same(entry['worker_counts'],worker['counts'],'entry worker counts')
    for k,v in author['expected_counts'].items():need(type(worker['counts'][k]) is int and worker['counts'][k]==v,'frozen work '+k)
    need(worker['errors']==[] and worker['partial_streams']=={} and worker['denied_events']==[] and worker['completed_worlds']==177,'complete worker scope')
    for k,v in [('Fresh6_read',False),('all_worlds_already_exposed',True),('new_deployment_admission',False),
        ('historical_B49_rejections_retained',True),('evaluation_law_claimed_candidate_own',False),('automatic_retry',False)]:
        need(worker[k] is v,'retained scientific limitation '+k)
    need(len(worker['stage_costs'])==1593 and all(x['completed'] is True for x in worker['stage_costs']),'all9x177 stages')
    for row in worker['stage_costs']:
        need(all(type(row[k]) in (int,float) and math.isfinite(row[k]) and row[k]>=0 for k in ['CPU_seconds','wall_seconds']),'finite stages')
    root=Path(author['execution_root'])
    claim=json.loads((root/'CLAIM.json').read_bytes());same(claim['protocol'],expected_pin,'once claim')
    need(claim['scientific_key']==author['scientific_key'] and claim['maximum_child_executions']==1
        and claim['automatic_retry'] is False,'unique one-call ledger')
    for item in parent['files_before_parent_result']:readpin(item,root)
    manifest=json.loads((root/'worker/OUTPUT_MANIFEST.json').read_bytes())
    need(manifest['manifest_excludes_itself'] is True and manifest['partial_streams']=={},'complete worker manifest')
    need(len({x['path'] for x in manifest['files']})==len(manifest['files']),'unique output namespace')
    for item in manifest['files']:readpin(item,root/'worker')
    need(sum(x['bytes'] for x in manifest['files'])==manifest['total_recorded_bytes'],'complete output accounting')
    return parent,worker

def run(p,out):
    author=json.loads(readpin(p['scientific_protocol']))
    previous=json.loads(readpin(p['previous_reviewed_protocol']))
    need(author['review_complete'] is True and previous['review_complete'] is False,'review-only final freeze')
    previous['review_complete']=True;same(author,previous,'no source/input/method drift after review')
    for group in ['source_pins','all_input_pins','numeric_dependency_pins']:
        for item in (author[group].values() if type(author[group]) is dict else author[group]):readpin(item)
    parent,terminal=initial_checks(p,author);worker=Path(author['scientific_output_root'])
    before=json.loads((worker/'NUMERIC_PROFILE_BEFORE.json').read_bytes())
    same(before,json.loads((worker/'NUMERIC_PROFILE_AFTER.json').read_bytes()),'unchanged actual numerical profile')
    same(before,author['numeric_profile'],'frozen numerical profile')
    same(terminal['baseline_observer_counts'],author['baseline_observer_expected_counts'],'all same-call observer counts')
    binding=json.loads(readpin(author['input_binding']));bundle=readpin(author['input_bundle'])
    archive=zipfile.ZipFile(__import__('io').BytesIO(bundle))
    inventory={x['name']:x for x in binding['inventory']}
    def member(item):
        need(all(item[k]==inventory[item['name']][k] for k in ['name','bytes','sha256']),'original member identity')
        raw=archive.read(item['name']);need(len(raw)==item['bytes'] and sha(raw)==item['sha256'],'original member bytes')
        C['file_hash_checks']+=1
        return json.loads(gzip.decompress(raw) if item['name'].endswith('.gz') else raw)
    cases=member(binding['cases_pin'])['cases']
    need(len(cases)==177 and sum(c['states'] for c in cases)==76984,'fixed exposed complete axes')
    reports=json.loads((worker/'ALL_CASE_COMPARISONS.json').read_bytes());need(len(reports)==177,'complete case report')
    groups={};rebuilt=[]
    for i,(case,report) in enumerate(zip(cases,reports)):
        need(time.monotonic()<p['_deadline'],'bounded independent verification wall')
        need(case['original_exposure']=='already_exposed','no fresh worlds')
        group='/'.join(case[k] for k in ['cohort','source_group','stratum']);groups[group]=groups.get(group,0)+1
        append(out,{'stage':'case_intent','ordinal':i,'case_id':case['case_id'],'counts':dict(C)})
        rebuilt.append(case_check(worker,report,case,member(case['world']),i));C['completed_worlds']+=1
        append(out,{'stage':'case_complete','ordinal':i,'counts':dict(C)})
    archive.close();same(groups,author['source_groups'],'all seven provenance groups')
    summary=summarize(rebuilt)
    same(summary,json.loads((worker/'STRATIFIED_VALUE_SUMMARY.json').read_bytes()),'independent all-state/root/group summaries')
    same(summary,terminal['stratified_summary'],'terminal summary exact identity')
    for k,v in p['expected_review_counts'].items():need(C[k]==v,'review count '+k)
    save(out,'REBUILT_STRATIFIED_SUMMARY.json',summary)
    return {'stratified_summary_sha256':sha(canonical(summary)),'all177':summary['all_exposed_177'],
        'author_measured_child_CPU_seconds':parent['terminal']['child_CPU_seconds'],
        'author_measured_parent_CPU_seconds':parent['parent_CPU_seconds'],
        'H48_scope':'complete bytes/finite range/identity/unchanged same-call observer source; no new tanh or head evaluation',
        'Bellman_scope':'ascending substitutions into stored values; no recursive construction or new DP',
        'original_B49_protection_rejections_retained':True,'new_deployment_admission':False,'all_worlds_exposed':True}

def main():
    need(len(sys.argv)==2 and not sys.flags.optimize and sys.flags.isolated==sys.flags.no_site==1,'fixed reviewer invocation')
    raw=(ROOT/'PROTOCOL_FROZEN.json').read_bytes();need(sha(raw)==sys.argv[1],'review protocol identity');p=json.loads(raw)
    for item in p['source_pins']:readpin(item)
    need(str(Path(sys.executable).resolve())==p['python_binary']['path'],'fixed reviewer interpreter')
    readpin(p['python_binary'])
    resource.setrlimit(resource.RLIMIT_CPU,(90,90));resource.setrlimit(resource.RLIMIT_AS,(1<<30,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(16<<20,)*2);resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    need(p['CPU_affinity'] in os.sched_getaffinity(0),'review CPU available');os.sched_setaffinity(0,{p['CPU_affinity']})
    out=ROOT/'execution_v1';out.mkdir(mode=0o700,exist_ok=False)
    fd=os.open(out.parent,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
    save(out,'CLAIM.json',{'execution_key':KEY,'protocol_sha256':sha(raw),'retry_forbidden':True,'new_Actor_or_DP_calls':0})
    start=time.process_time();wall=time.monotonic();p['_deadline']=wall+120;answer=None;error=None
    try:answer=run(p,out)
    except BaseException as e:error={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
    result={'schema':'wsp.b49-fixed177.independent-saved-posterior.v1','execution_key':KEY,
        'protocol_sha256':sha(raw),'review_status':'PASS' if error is None else 'FAIL','error':error,
        'counts':C,'result':answer,'CPU_seconds':time.process_time()-start,'CPU_seconds_process_total':time.process_time(),'wall_seconds':time.monotonic()-wall,
        'retry_count':0,'new_Actor_calls':0,'new_DP_passes':0,'new_model_JSON_parses':0,'new_candidates':0}
    save(out,'RESULT.json',result);print(json.dumps({k:result[k] for k in ['review_status','error','counts','CPU_seconds','wall_seconds']}))
    return 0 if error is None else 1

if __name__=='__main__':raise SystemExit(main())
