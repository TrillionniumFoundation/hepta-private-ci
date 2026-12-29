"""Read and parse frozen candidate text only; never import candidate modules."""
import ast
import difflib
import hashlib
import json
import os
from pathlib import Path

ROOT = Path('/workspace/scratch/29c21622cfa1')
SOURCE = ROOT / 'ndu_text_block_owner_v2_runner'
OUT = Path(__file__).resolve().parent

def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def stable(path):
    with path.open('rb') as f:
        a = os.fstat(f.fileno())
        raw = f.read()
        b = os.fstat(f.fileno())
    fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    if tuple(getattr(a,k) for k in fields) != tuple(getattr(b,k) for k in fields):
        raise ValueError('Source changed during read: ' + str(path))
    return raw

def main():
    checks = []
    def ck(name, okay, evidence=None):
        checks.append({'name':name, 'passed': bool(okay), 'evidence':evidence})
    sources = {}
    trees = {}
    for folder in ('source','execution'):
        for p in sorted((SOURCE/folder).rglob('*')):
            if not p.is_file():
                continue
            raw = stable(p)
            rel = p.relative_to(SOURCE).as_posix()
            sources[rel] = pin(raw)
            if p.suffix == '.py':
                node = ast.parse(raw,filename=str(p))
                compile(node,str(p),'exec')
                trees[rel] = node
                ck('parse-and-compile:'+rel, True)
    dependencies = json.loads(stable(SOURCE/'DEPENDENCIES.json'))
    for rel,row in dependencies.items():
        actual = stable(SOURCE/rel)
        original = stable(Path(row['origin']))
        expected = {k:row[k] for k in ('bytes','sha256')}
        ck('inherited-original:'+rel, actual==original and pin(actual)==expected,
           {'expected':expected, 'origin':row['origin']})
    old=stable(SOURCE/'source/original_t/text_block_generation.py').decode()
    new=stable(SOURCE/'source/research/text_block_generation.py').decode()
    old_fragment='''        budget.begin(label,spec[label])
        meter.snapshot('T_'+mode+'_budget_before',budget.record())
        try:
'''
    new_fragment='''        try:
            budget.begin(label,spec[label])
            meter.snapshot('T_'+mode+'_budget_before',budget.record())
'''
    ck('v1-exception-window-only', old.count(old_fragment)==1 and old.replace(old_fragment,new_fragment)==new)
    # Literal parsing plus independently written finite call multiplicities.
    tree=trees['source/research/tb2_counts.py']
    values={}
    for n in tree.body:
        if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name):
            try: values[n.targets[0].id]=ast.literal_eval(n.value)
            except (ValueError,TypeError): pass
    expected=dict(values['EXPECTED'])
    common=('missing','input','initial','terminal_state','terminal_composed','block_forward','block_validate','compose','hard_check')
    for mode,n in (('direct_T',2),('paid_state_T',8)):
        for label in common: expected['T_'+mode+'_'+label]=n
    for label in ('routing_state','routing_readout','kernel_actor_features','innovation','event_cdf','driven'):
        expected['T_paid_state_T_'+label]=8
    expected['T_paid_state_T_physical_tick']=8*16
    named=sum(expected.values())
    snapshots=sum(values['SNAPSHOT_BREAKDOWN'].values())
    ck('named-count',named==values['NAMED_CALLS']==1208,{'roles':len(expected),'total':named})
    ck('snapshots',snapshots==values['SNAPSHOTS']==647,values['SNAPSHOT_BREAKDOWN'])
    ck('captures',2*named+snapshots==values['CAPTURES']==3063)
    ck('events-and-frames',values['EVENTS']==2 and 2*named+snapshots+2==values['FRAMES']==3065)
    ck('local-budget-reservations',2*(2*9+8*31)==values['SNAPSHOT_BREAKDOWN']['local_budget_before_after']==532)
    ck('codec-decode',8+24*4+24*4+8==expected['codec_decode']==208)
    ck('serialize-visible-quality',expected['codec_serialize']==24*4==96 and
       expected['codec_assert_visible']==2*24*4==192 and expected['codec_quality']==24*4==96)
    ck('native-callbacks',2+2*(1+8+1)+2*8+1==values['SNAPSHOT_BREAKDOWN']['native_original']==39)
    # Read the candidate's literal fee contract without evaluating Fraction calls.
    ck('two-live-seal-and-one-final-close-source',
       "meter.snapshot(label+'_certificate',certificate);meter.store.flush(label+'_certificate_durable')" in
       stable(SOURCE/'source/research/tb2_recording.py').decode() and
       'close=store.close(); setup["group_closed"]=True' in stable(SOURCE/'source/runner/run_text_block.py').decode())
    for rel,expected_pin in sources.items():
        ck('unchanged-during-review:'+rel,pin(stable(SOURCE/rel))==expected_pin)
    answer={'schema':'runtime-hia.T-v2.source-review.partial.v1','passed':all(x['passed'] for x in checks),
      'scope':'source text, AST and saved-source identities only; final manifests may not yet exist',
      'candidate_imports':0,'scientific_operations':0,'target_payload_or_descriptor_reads':0,
      'source_member_count':len(sources),'python_parse_compile_count':len(trees),'dependencies_compared':len(dependencies),
      'sources':sources,'checks':checks,
      'known_author_correction':'Range target descriptor uses {row,source,targets,trace,partial_source}; author is closing ABI before freeze',
      'does_not_certify_actual_budget_completion':True,'frozen_candidate_mutations':0}
    raw=(json.dumps(answer,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode()
    dest=OUT/'STATIC_CORE_REVIEW.before_freeze.json'
    with dest.open('xb') as f: f.write(raw)
    print(json.dumps({'file':str(dest),**pin(raw),'passed':answer['passed'],
                      'checks':len(checks),'sources':len(sources),'AST':len(trees)},sort_keys=True))
    if not answer['passed']:
        print(json.dumps([x for x in checks if not x['passed']],ensure_ascii=False))

if __name__=='__main__':main()
