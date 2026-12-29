"""Extract static identities and numerical observations. No source is imported."""
import ast
import base64
import hashlib
import json
import zlib
from datetime import datetime
from pathlib import Path

R=Path(__file__).resolve().parents[1]
D=R/'local489'
PREFIX='research/cell_system_review_20261229/memory_utility_bridge/'
REV='19887a661693df01cf77f1c837b45d49f044e58d'
PINS={
'local489/index.json':'74c2cbb3c85b628f7db134a421721e2431048ba1319f54a5996e16b131e132b0',
'work464/projection464.json':'8bb5297b516c2f94646cca413335b1b68a35b21e5863116a51eb3c3bd43d810d',
'work484/results484.json':'c8e4bb510ed98902239e824f3d6ea566e4546071c82b67c9c9dde7c64af67ef2'}
def ok(test,label):
    if not test:raise ValueError(label)
def sha(b):return hashlib.sha256(b).hexdigest()
def pinned(name):
    b=(R/name).read_bytes()
    ok(sha(b)==PINS[name],name)
    return json.loads(b)

def upstream():
    raw={}; ids={}
    for r in pinned('local489/index.json'):
        if not r or not r['path'].startswith(PREFIX):continue
        name=r['path'][len(PREFIX):]
        b=(D/r['path']).read_bytes()
        blob=hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()
        ok(name not in raw and r['size']==len(b) and r['sha']==blob,name)
        raw[name]=b
        ids[name]=[len(b),blob,sha(b)]
    ok(len(ids)==19 and set(raw)=={p.name for p in (D/PREFIX).iterdir() if p.is_file()},'inventory')
    def read(name):return json.loads(raw[name])
    def matches(name,d):
        ok(d['sha256']==ids[name][2] and d['bytes']==ids[name][0],name)
        if 'lines' in d:ok(d['lines']==len(raw[name].splitlines()),name+' lines')
    static={}
    for v,suffix in [(1,''),(2,'_v2')]:
        tree=ast.parse(raw['check_variance_bound'+suffix+'.py'])
        static[v]=[sum(isinstance(x,ast.Assert) for x in ast.walk(tree)),
                   sum(isinstance(x,ast.Call) and isinstance(x.func,ast.Name) and x.func.id=='require'
                       for x in ast.walk(tree))]
    ok(static=={1:[5,0],2:[0,5]},'source checks')
    first=read('REVIEW_IDENTITY.json')
    follow=read('REVIEW_ADDENDUM_IDENTITY.json')
    for doc in (first,follow):
        ok(doc['external_peer_review'] is False,'review')
        matches(doc['review']['path'],doc['review'])
    for key,val in first['reviewed_sources'].items():matches(key,val)
    ok(follow['original_reviews_retained']['memory_review_sha256']==ids['REVIEW.md'][2],'review1')
    components=[(key.split('/')[1],val) for key,val in follow['inputs'].items()
                if key.startswith('memory_utility_bridge/')]
    ok(len(components)==8,'addendum inputs')
    for key,val in components:matches(key,val)
    ok(first['executions']['grid']==follow['reviewer_experiments_run']==0,'reviewer execution')
    runs=[]; common=None
    for v,tag in ((1,''),(2,'_V2')):
        freeze='SOURCE_FREEZE'+tag+'.json'
        f=read(freeze)
        e=read('EXECUTION'+tag+'.json')
        src='check_variance_bound'+tag.lower()+'.py'
        for key,val in f['files'].items():matches(key,val)
        ok(f['files']==e['source_before' if v==2 else 'before'],'before')
        ok((e['source_unchanged_after'] if v==2 else e['source_unchanged'] and e['after']==f['files']),'after')
        ok(e['source_freeze_sha256' if v==2 else 'freeze_sha256']==ids[freeze][2],'freeze')
        ok(f['training_steps']==e['model_training_steps' if v==2 else 'training_steps']==
           e['ndu_solver_executions']==e['policy_optimizations']==0,'work')
        protocol=f['protocol']
        values=[x.split(',') for x in protocol['profiles' if v==2 else 'value_profiles']]
        grid=protocol['grid_denominator' if v==2 else 'denominator']
        ok(protocol['all_ordered_law_pairs'] and protocol['sharpness_epsilon']=='1/2^54','grid')
        for i,r in enumerate(e['executions'] if v==2 else [e]):
            label=r.get('label','v1')
            ext=tag+'_'+label if v==2 else ''
            out='RESULT'+ext+'.json'
            err='stderr'+ext+'.log'
            d=read(out)
            ok(datetime.fromisoformat(f['frozen_utc'])<datetime.fromisoformat(r['started_utc']),'record order')
            ok([Path(r['command'][0]).name]+r['command'][1:]==(f['entries'][i] if v==2 else f['entry']),'argv')
            ok(r['stdout_sha256' if v==1 else 'result_sha256']==ids[out][2],'result')
            ok(d['source_sha256']==ids[src][2] and r['exit_code']==0 and d['all_passed'] is True,'result/source')
            ok(r['stderr_sha256']==ids[err][2] and r['stderr_bytes']==ids[err][0]==0,'stderr')
            ok(d['value_profiles']==values and d['grid_denominator']==grid,'protocol')
            if v==2:
                a=follow['root_executions_observed'][i]
                ok(a['label']==label and r['passed'] and not d['uses_assert_for_qualification'],'paired')
                ok(a['optimization']==d['python_optimization_level']==r['actual_python_optimization_level']==i,'mode')
                ok(a['debug']==d['python_debug']==r['actual_python_debug']==(i==0),'debug')
                ok(a['explicit_checks']==r['explicit_checks_executed']==d['checks_executed'] and
                   a['ordered_pairs']==d['ordered_law_profile_comparisons'],'coverage')
            else:
                ok(r['stdout_bytes']==ids[out][0] and 'python_optimization_level' not in d,'V1 mode unobserved')
            row={k:d[k] for k in ['grid_denominator','value_profiles','probability_laws',
                 'ordered_law_profile_comparisons','zero_distance_comparisons','largest_mean_bound_ratio',
                 'largest_variance_bound_ratio','sharpness_epsilon','sharpness_variance_bound_ratio',
                 'invalid_quarter_constant_rejected','training_steps','ndu_solver_executions','policy_optimizations']}
            if common is None:common=row
            ok(row==common,'same observations')
            runs.append(dict(version=v,mode=label,python=d['python'],opt=d.get('python_optimization_level'),
                debug=d.get('python_debug'),checks=d.get('checks_executed'),rc=r['exit_code'],stderr=r['stderr_bytes']))
    return dict(commit=REV,files=ids,static_assert_require=static,observations=common,runs=runs)

def prior():
    old=pinned('work464/projection464.json')
    bridge=pinned('work484/results484.json')
    ok(old['commit']==bridge['comparison_source'] and bridge['fixed']['work464/projection464.json']==
       PINS['work464/projection464.json'],'source link')
    ok(old['lag_fields']==['lag','correct_mean_nll','wrong_delta','wrong_plus','wrong_minus',
       'wrong_equal','absent_delta','absent_plus','absent_minus','absent_equal'],'layout')
    ok(old['bigram']['nll_nats_per_byte']==bridge['pg12_bigram'] and
       old['bigram']['target_bytes']==bridge['pg12']['total'],'target')
    prefix=[]; whole=[]; streams={}
    for r in old['rows']:
        m=r['metrics']; s=r['seed']
        ok(r['training_steps']==r['selected_step']==100 and r['target_updates']==204800,'old training')
        ok(m['target_bytes']==173278 and m['chunks']==682,'PG12')
        ok(streams.setdefault(s,r['batch_stream_sha256'])==r['batch_stream_sha256'],'old stream')
        lags=[(x[0],x[2],x[6]) for x in r['lags'] if x[0] in (128,256)]
        ok(all(sum(x[3:6])==sum(x[7:])==128 for x in r['lags']),'cases')
        ok([a[0] for a in lags]==[128,256],'lags')
        prefix.append((s,r['arm'],m['nll_nats_per_byte'],*lags[0][1:],*lags[1][1:]))
    for batch in bridge['per_seed']:
        s=batch['seed']
        b=(R/'work471'/f'host{s}.b64').read_bytes()
        ok(sha(b)==bridge['receipts_base64_sha256'][str(s)],'CPU origin')
        cpu=json.loads(zlib.decompress(base64.b64decode(b)))
        ok(cpu['stage']=='complete' and cpu['seed']==s and cpu['book']==old['freeze']['training_source_sha256'],'input')
        for r in cpu['runs']:
            arm=r['name']+'.'+r['mode']
            ref=batch['rows'][arm]; m=r['whole']
            ok(m['target_bytes']==173278 and m['chunks']==682 and r['seed']==s and r['final']==r['after'],'reloaded')
            ok(r['canonical_xy']==streams[s] and m['nll_nats_per_byte']==ref['pg12'],'paired')
            ok(min(r['validation'],key=lambda a:a[1])[0]==r['selected']==ref['selected_big_step']==100,'selection')
            ok(r['targets']==ref['selected_targets']==204800 and r['updates']==ref['selected_update'],'budget')
            whole.append((s,arm,ref['pg12'],r['updates']))
    return dict(prefix=prefix,whole=whole,bigram=bridge['pg12_bigram'],seeds=bridge['seeds'],
        target_bytes=bridge['pg12']['total'],chunks=bridge['pg12']['chunks'],windows=128,
        per_training=204800,distinct_streams=len(set(streams.values())),
        receipts=bridge['receipts_base64_sha256'],new_blind=bridge['new_blind_units'])

if __name__=='__main__':
    print(json.dumps(dict(pins=PINS,bridge=upstream(),history=prior()),indent=2,sort_keys=True))
