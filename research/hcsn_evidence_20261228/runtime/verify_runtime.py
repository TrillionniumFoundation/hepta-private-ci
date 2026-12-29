"""Offline validation of closed directory coverage and scoped Native24 call sites."""
import argparse
from collections import Counter,defaultdict
import csv
from hashlib import sha1,sha256
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent


def check(test,label):
    if not test:
        raise ValueError(label)


def rows(base,table):
    for name,pin in sorted(table.items()):
        check(Path(name).name == name and name.endswith('.tsv'),'table')
        f = base/name
        check(sha256(f.read_bytes()).hexdigest()==pin,name)
        with f.open(encoding='utf-8') as stream:
            yield from csv.DictReader(stream,delimiter='\t')


def expand(text,limit):
    values = set()
    for group in text.split(','):
        pair = group.split('-')
        lo,hi = int(pair[0]),int(pair[-1])
        check(len(pair)<=2 and 0<=lo<=hi<limit and (not values or max(values)<lo),'index range')
        values.update(range(lo,hi+1))
    return values


def collect(card,stage):
    raw = (stage/'modules.json').read_bytes()
    check(sha256(raw).hexdigest()==card['stage_sha256'],'earlier audit')
    prior = json.loads(raw)
    modules = list(rows(stage,prior['module_index']))
    ids = {i:expand(r['tip_ids'],6061) for i,r in enumerate(modules) if r['category']=='codex-rs'}
    add = list(rows(HERE,card['added_index']))
    fresh = {(r['prefix'],r['tree']):r for r in add}
    check(len(fresh)==len(add)==913,'added trees')
    stats = defaultdict(Counter)
    counts = Counter()
    group = defaultdict(set)
    trees = set()
    for r in rows(stage,prior['runtime_index']):
        p,k = r['prefix'],r['object']
        family = p.split('/')[1]
        check(k not in trees,'tree uniqueness')
        trees.add(k)
        mids = expand(r['module_ids'],len(modules))
        tips = set().union(*(ids[i] for i in mids))
        stat = stats[family]
        stat['trees'] += 1
        if r['files']=='-':
            r = fresh.pop((p,k))
            stat['added'] += 1
        hits = int(r['hcsn_paths'])
        check(0<=hits<=int(r['files']),'path counts')
        stat['trees_with_hcsn'] += int(hits>0)
        for tip in tips:
            check((p,tip) not in group,'crate coverage')
            group[p,tip] = k
            counts[p,tip] += hits
    check(not fresh and len(trees)==card['distinct_trees'] and dict(stats)==card['status'],'tree totals')
    prior_hits = {(r['path'],r['object'],int(r['bytes'])) for r in rows(stage,prior['runtime_entries'])}
    hits = {}
    memberships = set()
    for r in rows(HERE,card['files_index']):
        path,b,n = r['path'],r['blob'],int(r['bytes'])
        p = '/'.join(path.split('/')[:2])
        tips = expand(r['tip_ids'],6061)
        check(n>=0 and 'hcsn' in path.lower() and re.fullmatch('[0-9a-f]{40}',b),'path')
        check(len({group[p,t] for t in tips})==int(r['trees']),'trees per file')
        check((path,b,n) not in hits,'duplicate pair')
        hits[path,b,n] = tips
        for tip in tips:
            check((tip,path) not in memberships,'multiple files at a path')
            memberships.add((tip,path))
            counts[p,tip] -= 1
    check(not any(counts.values()),'per-tip path counts')
    check(prior_hits<=hits.keys() and len(hits)-len(prior_hits)==card['added_pairs'],'earlier files')
    check(len(hits)==card['pairs'] and len({p for p,b,n in hits})==card['distinct_paths']
          and len({b for p,b,n in hits})==card['distinct_blobs'],'distinct hits')
    return hits,prior


def verify_files(card,folders):
    refs = {}
    sources = {}
    for r in rows(HERE,{'sources.tsv':card['sources_sha256']}):
        key = r['blob']
        check(key not in refs and re.fullmatch('[0-9a-f]{40}',key),'source index')
        refs[key] = r['path']
        if not folders:
            continue
        candidates = (folder/(prefix+key) for folder in folders for prefix in ('','src-','rt-','extra-'))
        f = next((f for f in candidates if f.is_file()),None)
        check(f is not None,'missing '+key)
        raw = f.read_bytes()
        check(sha256(raw).hexdigest()==r['sha256'] and len(raw)==int(r['bytes']),'content')
        check(sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()==key,'Git blob')
        sources[key] = raw.decode()
    check(len(refs)==160,'indexed sources')
    if folders:
        b = next(k for k,p in refs.items() if p.endswith('/hcsn_cell_input.rs'))
        check(all(s in sources[b] for s in ('manifest.encoded_size_bytes != 10_664',
                    'SharedTerminalRuntimeRequestV1::LoadPenPhase','HcsnPenPhaseProfileV1::native_scalar()')),
              'restored Pen restriction')
        requirements = {
            'hcsn_parameters_v2.rs': ('HCSNPB02', 'ProtectedLinearReadout => (2..=256)',
                '!(1..=4096).contains(&self.input_width)', 'coefficient.mul_add(*feature, *sum)',
                'value.to_be_bytes()'),
            'hcsn_parameter_consumer_v2.rs': ('state.block.evaluate(features)',
                'authority: AuthorityPosture::DENY_ALL'),
            'hcsn_learning_v2.rs': ('ProtectedMinimaxEdit => HcsnParameterFamilyV2::ProtectedLinearReadout',
                'evidence.solver_trace','evidence.cost_receipt'),
            'hcsn_shadow_readout.rs': ('pub struct FrozenFlowRow', 'row.initial_active_first_risk',
                'row.expected_event_count', 'row.marked_event_count[0]'),
            'hcsn_streaming_update.rs': ('pub struct HcsnStreamingUpdatePortV1','pub fn prepare(')}
        for name,phrases in requirements.items():
            bodies = [sources[k] for k,p in refs.items() if p.endswith('/src/'+name)]
            check(bodies and all(all(x in body for x in phrases) for body in bodies),name)
    return refs,sources


def routes(card,hits,prior,folders,root):
    refs,source = verify_files(card,folders)
    tips = {}
    if root:
        raw = (root/'coverage.json').read_bytes()
        check(sha256(raw).hexdigest()==prior['tips_manifest'],'tip manifest')
        tips = {int(r['id']):r['commit'] for r in rows(root,json.loads(raw)['object_tables'])}
    by_tip = defaultdict(dict)
    for r in rows(HERE,{'routes.tsv':card['routes_sha256']}):
        i,b = int(r['tip_id']),r['blob']
        check(not tips or tips[i]==r['commit'],'tip commit')
        p = refs[b]
        check(p not in by_tip[i],'route duplicate')
        by_tip[i][p] = b
    for (p,b,n),members in hits.items():
        if 'native24' in p:
            check(members=={i for i,current in by_tip.items() if current.get(p)==b},'Native24 file tips')
    check(len(by_tip)==card['native24_tips'],'tip count')
    base = 'codex-rs/hepta-'
    neuron = base+'neuron/src/'
    agent = base+'agentd/src/'
    n = Counter()
    mixed = 0
    for i,items in by_tip.items():
        def require(p,*phrases):
            check(p in items,p)
            if folders:
                text = source[items[p]]
                check(all(s in text for s in phrases),p+' terms')
        for family,magic in [('cyclic','CY'),('polynomial','PY'),('compact','CF')]:
            p = 'hcsn_native24_'+family+'.rs'
            if neuron+p not in items:
                continue
            n[p] += 1
            model = 'HcsnNative24'+family.title()+'V1'
            function = 'predict_contexts' if family=='compact' else 'predict_fixed_contexts'
            require(neuron+p, 'HCSN'+magic+'01','pub fn '+function)
            require(neuron+'lib.rs','pub use hcsn_native24_'+family+'::'+model+';')
            require(base+'neuron/examples/native24_'+family+'_cold.rs',model+'::load','model.'+function)
        if agent+'hcsn_native24_model.rs' in items:
            n['hcsn_native24_model.rs'] += 1
            mixed += int(neuron+'hcsn_native24_compact.rs' in items)
            require(agent+'lib.rs','mod hcsn_native24_model;')
            require(agent+'shared_terminal_runtime_protocol.rs','LoadNative24(','PredictNative24 {')
            require(agent+'shared_terminal_runtime.rs','pub fn with_native24_family(',
                    'Request::LoadNative24(','Request::PredictNative24 {','self.predict_native24(')
            require(agent+'shared_terminal_native24_runtime.rs',
                    'replay.load_native24_cyclic(','replay.predict_native24_cyclic(')
            require(agent+'hcsn_native24_model.rs','HcsnNative24CyclicV1::load(',
                    'state.model.predict_fixed_contexts()', 'authority: AuthorityPosture::DENY_ALL')
        if folders:
            for p,b in items.items():
                if p.startswith(agent):
                    check(not re.search('HCSN(?:CF|PY)01|native24_?(?:compact|polynomial)',source[b],re.I),p)
    check(dict(n)==card['profile_tips'] and mixed==63,'profile coverage')
    print('Verified',len(by_tip),'Native24 tips',dict(n),'source objects',len(source))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',type=Path)
    p.add_argument('--tips',type=Path)
    p.add_argument('--sources',nargs='+',type=Path)
    args = p.parse_args()
    card = json.loads((HERE/'runtime.json').read_bytes())
    hits,prior = collect(card,args.stage)
    routes(card,hits,prior,args.sources,args.tips)
    print('Verified',card['distinct_trees'],'Rust trees and',len(hits),'path/blob pairs')
