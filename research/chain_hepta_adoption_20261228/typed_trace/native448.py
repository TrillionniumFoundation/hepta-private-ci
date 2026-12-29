"""Three additional existing library cases on the frozen P421 Rust source.

Run:    python3 -ISBO native448.py "$SRC" ../target321 > native448.json
Audit:  python3 -ISBO native448.py --verify native448.json
Plan:   python3 -ISBO native448.py --plan

Use a flat P421 staging directory for execution. The verifier uses only the flat
typed_trace support files and prior receipts. No original Rust input is needed
for receipt verification. Selection is by exact test name, never by substring.
"""
import hashlib
import json
from pathlib import Path
import runpy
import sys

P = Path(__file__).resolve().parent
S = P if (P / 'native421.py').exists() else P.parent / 'bundle431/typed_trace'
OLD = '1f095df58c51c5c802a46f8fee1cb7e02ebbf54a08820719b13eacc7d667d067'
INTEGRATION = '7bc16aa03a76ec196e3dacdc82f7a68710cc2b12d154cbb25ed62ff5d784a000'
NAMES_LOG = '6072d99e773815b9d09794a496f5228e6fae0a0a0153ae3e324e4787468a85fd'

# The reviewed helpers use normal typed inputs. The runtime returns Ok(abstain)
# under its fixture's calibration, with the ordinary unmodified fake model.
CASES = {
    'step': ['tests::step_is_deterministic_and_authority_free'],
    'sparse': ['sparse::tests::supplied_numeric_values_are_bound_not_just_caller_digest'],
    'runtime': ['runtime::tests::collapse_or_ood_forces_abstention_without_granting_authority'],
}
FILES = {
    'lib_tests.rs': '4465317bc7d681527759d8f3af648ad9cd613e79',
    'sparse_tests.rs': '2724f18dcffc795cf234d272453cd960ae6ad12d',
    'runtime_tests.rs': '903c681bf5d7821bfbd8ad0c81e6324b6d32807c',
}

def check(ok, label):
    if not ok:
        raise ValueError(label)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def pinned(name, pin):
    raw = (S/name).read_bytes()
    check(sha(raw)==pin, 'fixed '+name)
    return raw

pinned('native421.py','4426246252d04283947a9d2a3a592f7e811104d54bdeb960985cdd998a5ca552')
n = runpy.run_path(str(S/'native421.py'))
u,d,e,A,B,plan = (n[k] for k in ('u','d','e','A','B','plan'))
ROSTER = plan['roster']
NEW = {k for group in CASES.values() for k in group}
PRIOR = {k for group in n['chosen'].values() for k in group}
OTHER = {k for spec in e['REG'].values() for k in spec[3]}
check(len(PRIOR)==108 and len(OTHER)==6 and len(NEW)==3 and len(PRIOR|OTHER|NEW)==117,
      'disjoint new keys')
check(ROSTER['count']==347 and plan['compiled_source']=='b4f371b24ff93f8bbd0d25852c62f5e3b48079d4',
      'fixed upstream library')
DECISION = dict(cases=CASES, files=FILES, roster=ROSTER, target_plan=n['PLAN'],
                prior_library=OLD, prior_integrations=INTEGRATION, original_log_sha256=NAMES_LOG)
IDENTITY = sha(n['canonical'](DECISION))

def select(raw):
    count=n['listing_checks'](raw)
    full=u['labels'](raw)
    check(count==347 and len(full-PRIOR)==239 and NEW <= (full-PRIOR)
          and sha(raw)==ROSTER['listing_sha'], 'all registered, all new')
    return count

def inner(state,params):
    ws,deps=n['setup'](state,params)
    root=ws/B
    reviewed={name:d['gitid']('blob',(root/'src'/name).read_bytes()) for name in FILES}
    check(reviewed==FILES,'reviewed sources')
    state.update(selected_plan=IDENTITY, reviewed=reviewed)
    image=d['build'](state,ws,B,deps)
    check(state[A]['inputs']==plan['infer_inputs'] and state[B]['inputs']==plan['neuron_inputs'],
          'same input counts')
    raw=d['run'](state,'listing',[str(image),'--list','--format','terse'],12,root)
    count=select(raw)
    state['listing']['count']=count
    ignored=d['run'](state,'ignored',[str(image),'--list','--ignored','--format','terse'],12,root)
    check(not ignored,'no ignored tests')
    state['groups']={}
    for name,keys in CASES.items():
        u['single'](state,root,image,name,keys,count)
    state['final_source']=d['tree'](root/'src')
    check(state['final_source']==state['compiled_source'],'unchanged inputs')
    check(sha(image.read_bytes())==state[B]['image'][1],'unchanged image')
    state['complete']=all(g['complete'] for g in state['groups'].values())

def previous():
    old=json.loads(pinned('native421.json',OLD))
    pinned('native424.json',INTEGRATION)
    pinned('replay424.py','cda7952d020725d5d5fa9e7cd923239ef45e2ffd8072c7427a0033fccedfb87d')
    reference=runpy.run_path(str(S/'replay424.py'))['verify'](S/'native424.json')
    earlier={key for group in old['groups'].values() for key in group['test']['passed']}
    other={key for group in reference['selected'].values() for key in group}
    check(earlier==PRIOR and other==OTHER and reference['combined']==dict(
          library_passed=108,integration_passed=6,distinct_passes=114,registered_or_inherited=366,
          not_run=252),'verified prior receipts')
    check(reference['tree']==plan['compiled_source'] and reference['commit']==plan['commit'],
          'same commit and library')
    return old, reference['combined']

def verify(path):
    old,combined=previous()
    state=u['audit'](path,P/'native448.py')
    check(state['selected_plan']==IDENTITY and state['reviewed']==FILES and not state['extra'],
          'selection, source and no extensions')
    for k in ('target_commit','target_plan','delta_files','compiled_source','lib_blob','final_source'):
        check(old[k]==state[k],'P421 '+k)
    for pkg in (A,B):
        for k in ('inputs','inputs_sha','argv_sha','image'):
            check(old[pkg][k]==state[pkg][k], 'identical '+pkg+' '+k)
    listed=state['listing']
    check((listed['count'],listed['stdout_sha'],listed['stdout_bytes'])==
          (ROSTER['count'],ROSTER['listing_sha'],ROSTER['listing_bytes']),'identical full registry')
    counts=u['recount'](state,CASES,ROSTER['count'])
    passed={k for row in state['groups'].values() for k in row['test']['passed']}
    check(passed==NEW and all(x==1 for x in counts.values()),'three exact new passes')
    total=len(PRIOR|NEW)
    merged=total+combined['integration_passed']
    return dict(commit=plan['commit'], source=state['final_source'], image=state[B]['image'],
                plan=IDENTITY, receipt=sha(path.read_bytes()), prior=[OLD,INTEGRATION],
                cases=CASES, reviewed=FILES, this_run=len(passed), this_run_integrations=0,
                prior_unique_library=len(PRIOR), prior_unique_integrations=combined['integration_passed'],
                combined_unique_library=total, registered_library=ROSTER['count'],
                remaining_library=ROSTER['count']-total, combined_unique=merged,
                registered_or_inherited=combined['registered_or_inherited'],
                remaining_combined=combined['registered_or_inherited']-merged,
                compile_ns={k:state[k]['elapsed_ns'] for k in (A,B)},
                case_ns={k:row['test']['elapsed_ns'] for k,row in state['groups'].items()})

if __name__=='__main__':
    if sys.argv[1:2]==['--verify'] and len(sys.argv)==3:
        print(json.dumps(verify(Path(sys.argv[2])),indent=2,sort_keys=True))
    elif sys.argv[1:]==['--plan']:
        print(json.dumps(dict(**DECISION,plan=IDENTITY,source=plan['compiled_source'],
             previous=previous()[1],launcher=sha((P/'native448.py').read_bytes())),indent=2,sort_keys=True))
    else:
        check(S==P and (sys.argv[1:]==['inner'] or len(sys.argv)==3),'flat P421 support directory')
        e['main'](inner,'native448.py',u['SUPPORT']+['native421.py','plan421.json','delta421.gz','native448.py'])
