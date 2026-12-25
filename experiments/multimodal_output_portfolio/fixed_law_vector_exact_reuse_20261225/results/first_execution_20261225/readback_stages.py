"""Only read original JSON; no scientific imports, constructors or kernels."""
from collections import Counter
from fractions import Fraction as F
from itertools import product
import hashlib,json,math,struct
from pathlib import Path
BASE=Path('/tmp/hepta_bounded_tree400_29c21622cfa1')
SCI=BASE/'fixed_law_exact_reuse_first_execution_v1/science'
OUT=BASE/'exact_reuse_first_result_handoff_v1'
NAMES=('duplicates','nominal_zero','two_stage','costs','endpoint_one')
LOGICAL={'record_attempts':'record_attempts','records_completed':'records_completed','terminal_records':'terminal_records','risk_terms_completed':'risk_terms_completed','implicit_attempted':'logical_backup_requests','implicit_completed':'logical_backup_completed'}
def read(p): return json.loads((SCI/p).read_text())
def lines(p):
    r=[json.loads(x) for x in (SCI/p).read_text().splitlines()]
    assert [x['index'] for x in r]==list(range(len(r)))
    return r
def bits(v):
    if type(v) is float: return ('f64',struct.pack('>d',v).hex())
    if isinstance(v,(list,tuple)): return tuple(map(bits,v))
    if isinstance(v,dict): return tuple((k,bits(x)) for k,x in sorted(v.items()))
    return v
def winner(rows,bounds,cap,minimum):
    r=[x for x in rows if x['max_work']<=cap and all(F(a)<=b for a,b in zip(x['moments'],bounds)) and (minimum is None or x['utility']>=minimum)]
    return None if not r else min(r,key=lambda x:(-x['utility'],x['ordinal']))['ordinal']
def model_check(name):
    p='models/'+name+'/'
    old,new=read(p+'CLASSIC_RECORDS.json'),read(p+'REUSE_RECORDS.json')
    assert bits(old)==bits(new)
    model,index,row,entries=[read(p+n) for n in ['MODEL.json','INDEX.json','BEFORE_ASSERTIONS.json','CACHE_ENTRIES.json']]
    c,r=lines(p+'classic.jsonl'),lines(p+'reuse.jsonl')
    for a,b in LOGICAL.items(): assert row['classic_ledger'][a]==row['reuse_ledger'][b]
    diag=lambda z,phase:[(x['diagnostic'],x['utility']) for x in z if x['phase']==phase]
    assert bits(diag(c,'implicit_returned'))==bits(diag(r,'logical_backup_returned'))
    assert row['classic_ledger']==next(x['ledger'] for x in reversed(c) if 'ledger' in x)
    assert row['reuse_ledger']==next(x['ledger'] for x in reversed(r) if 'ledger' in x)
    assert len(entries)==row['reuse_ledger']['cache_entries']==row['reuse_ledger']['actual_kernel_completed']
    assert len({bits(x['key']) for x in entries})==len(entries)
    flat={x['ordinal']:x for rr in new.values() for x in rr}
    assert sorted(flat)==list(range(row['all_records']))
    assert row['all_records']==sum(map(len,new.values())) and row['root_records']==len(new[model['root']])
    for x in flat.values(): assert all(i is None or i in flat for i in x['children'])
    certs=0
    for node,rr in new.items():
        local={x['ordinal']:x for x in rr}; retained=set(index['retained'][node]); omitted={int(k):v for k,v in index['certificates'][node].items()}
        assert retained.isdisjoint(omitted) and retained|set(omitted)==set(local)
        for i,j in omitted.items():
            x,y=local[i],local[j]
            assert j in retained and y['law_ids']==x['law_ids'] and y['max_work']<=x['max_work']
            assert all(F(a)<=F(b) for a,b in zip(y['moments'],x['moments']))
            assert y['utility']>x['utility'] or (y['utility']==x['utility'] and j<i)
            certs+=1
    root_cap=next(x['cap'] for x in c if x['phase']=='model_admitted')
    nodes={x['id']:x for x in model['nodes']}; caps={}
    def visit(node,cap):
        assert node not in caps
        caps[node]=cap
        for a in nodes[node]['actions']:
            for child in a.get('children',[]):
                if child is not None: visit(child,cap-a['work'])
    visit(model['root'],root_cap)
    return row,new,index,flat,caps,certs

def query_check(name,new,index,flat,caps):
    expected=set()
    for node,rr in new.items():
        if not rr: continue
        axes=[sorted({F(1,100),*(F(x['moments'][j]) for x in rr),max(F(x['moments'][j]) for x in rr)+1}) for j in range(len(rr[0]['law_ids']))]
        ts=[None,*sorted({x['utility'] for x in rr}),math.nextafter(max(x['utility'] for x in rr),math.inf)]
        for b,c,m in product(product(*axes),range(1,caps[node]+1),ts): expected.add((node,b,c,bits(m)))
    observed=set(); rows=lines('queries/'+name+'.jsonl')
    for q in rows:
        b=tuple(map(F,q['bounds'])); key=(q['node'],b,q['cap'],bits(q['minimum']))
        assert key not in observed
        observed.add(key)
        full=winner(new[q['node']],b,q['cap'],q['minimum'])
        indexed=winner([flat[i] for i in index['retained'][q['node']]],b,q['cap'],q['minimum'])
        assert q['original']==q['indexed']==full==indexed
    assert expected==observed and len(rows)<=20000
    return len(rows)

def main():
    comparisons=[]; queries={}; certificates=0; payloads={}; indices={}
    for name in NAMES:
        row,new,index,flat,caps,certs=model_check(name)
        comparisons.append(row);certificates+=certs
        queries[name]=query_check(name,new,index,flat,caps)
        payloads[name]=new;indices[name]=(index,flat)
    keys=read('keys/KEY_PROBES.json')
    assert len(keys['tests'])==10 and all(ok is True for _,ok in keys['tests'])
    assert keys['direct_coefficient_map_calls']==1 and keys['direct_implicit_kernel_calls']==0
    zero=payloads['nominal_zero']['r'];assert len(zero)==9 and len({F(x['moments'][1]) for x in zero})==3
    own=read('ownership/OWNERSHIP.json');otr=lines('ownership/ownership.jsonl')
    assert own['refusal_count']==len(own['refusals'])==14 and len(otr)==28
    for j,refusal in enumerate(own['refusals']):
        a,b=otr[2*j:2*j+2]
        assert a['phase']=='before_ownership_refusal' and b['phase']=='ownership_refused'
        assert a['name']==b['name']==refusal['name'] and b['error']==refusal['error']
    index,flat=indices['two_stage'];baseline=flat[own['omitted_baseline_ordinal']]
    assert baseline['ordinal'] not in index['retained']['r']
    rp,rb=own['replanned'],own['reassembled']
    assert flat[rb['record']]['children'][0]==rp['record']
    assert rb['bounds']==baseline['moments'] and rb['remaining_work']==3
    assert rp['remaining_work']==rb['remaining_work']-baseline['local_work']
    assert own['nominal_zero_child']['nominal_zero_extension'] is True and own['nominal_zero_child']['law_ids']==['l1']
    failures=read('failures/FAILURES.json');assert len(failures)==5
    classic=[x['classic_ledger'] for x in comparisons];reuse=[x['reuse_ledger'] for x in comparisons]
    for f in failures:
        a,b=f['runs']
        assert a==read('failures/'+f['name']+'/classic_ERROR.json') and b==read('failures/'+f['name']+'/reuse_ERROR.json')
        assert a['message']==b['message'] and a['error_type']==b['error_type']
        for x,y in LOGICAL.items(): assert a['ledger'][x]==b['ledger'][y]
        for profile,saved in [('classic',a),('reuse',b)]: assert lines('failures/'+f['name']+'/'+profile+'.jsonl')[-1]['ledger']==saved['ledger']
        classic.append(a['ledger']);reuse.append(b['ledger'])
    totals=read('BEFORE_FINAL_ASSERTIONS.json')
    assert totals=={'models':5,'root_records':41,'all_records':76,'classic_kernels':49,'reused_kernels':8,'cache_hits':41}
    assert [x['phase'] for x in lines('qualification.jsonl')]==['before_new_fixture_factory','before_differential_compilation','before_complete_query_grids','before_exact_key_probes','before_actual_owner_promises','before_fixed_failure_prefixes']
    total=lambda rows:dict(sum((Counter(x) for x in rows),Counter()))
    cost={'classic_all_ten_compilations':total(classic),'reuse_all_ten_compilations':total(reuse),'additional_direct_coefficient_map_calls':1,'additional_direct_implicit_kernel_calls':0,'new_qvi_steps':0,'optimizer_updates':0}
    recovered={'schema':'hepta.exact-reuse.readback-recovery.v1',
      'original_execution_exit_code':1,'original_final_result_missing':True,
      'status':'saved_numeric_stages_verified_original_finalization_failed',
      'source_commit':'4e9670f5c128f4fcd4ad3ba5d83ea5a449b85f19',
      'source_manifest_sha256':'5e061a695f82892e4ded9b1bc133a9562896e646ddcd262e5531deb3ddef3abe',
      'source_transport_sha256':'370cc290d805aad7089ecc9dc761817b743a7f9af116c088365fe467ad56a1c6',
      'totals':totals,'cases':comparisons,'queries':queries,
      'total_saved_and_independently_checked_queries':sum(queries.values()),
      'checked_index_certificates':certificates,'keys_original':keys,
      'ownership_original':own,'failures_original':failures,'full_first_execution_cost':cost,
      'missing_unrecoverable_values':{'original_inner_total_wall_seconds':None,'original_RESULT_json_bytes':None,'original_science_FILE_MANIFEST_json_bytes':None},
      'limitations':['This is a new readback summary, not a replacement original RESULT or a successful original process exit.',
       'Python object addresses and is-relations cannot be recreated from JSON. Original runtime assertions returned before final serialization; the reader verifies saved ordinals, children, risks, words and refusal records.',
       'No numerical backup, coefficient map, fixture constructor, original qualification, model or training call. Query comparisons use retained records only.',
       'No timing speedup or asymptotic complexity conclusion. Complete enumeration and risk operations remain.'],
      'readback_kernel_calls':0,'readback_scientific_module_imports':0}
    path=OUT/'RECOVERED_STAGE_SUMMARY.json'
    with path.open('x') as stream: stream.write(json.dumps(recovered,sort_keys=True,indent=2,allow_nan=False)+'\n')
    print(json.dumps({'path':str(path),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'queries':queries,'certificates':certificates,'cost':cost},sort_keys=True))

if __name__=='__main__': main()
