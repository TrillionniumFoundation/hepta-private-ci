"""Read the recorded audit workspace in place. Never writes, contacts Git or runs a build."""
import ast
import re
import runpy
import json
from pathlib import Path

v = runpy.run_path(str(Path(__file__).resolve().with_name('verify.py')))
need, get, sha, oid, git_tree = (v[k] for k in ('need', 'get', 'sha', 'oid', 'git_tree'))


def one(pattern, text):
    hits = re.findall(pattern, text, re.M)
    need(len(hits) == 1, pattern)
    return hits[0]


def log(s, tag, failed=False):
    rc = int(failed)
    data = get(s / 'logs' / (tag + ('-failed' if failed else '-succeeded') + '.json'))
    need(data['state'] == ('failed' if failed else 'succeeded') and data['exit'] == rc, tag)
    return data['output']


def cases(text, key, selectors):
    rows = []
    chunks = re.split(r'^run ' + key + r'-(\d+) ', text, flags=re.M)[1:]
    need(len(chunks) == 2*len(selectors), 'case count')
    for i, name in enumerate(selectors):
        n, chunk = chunks[2*i:2*i+2]
        rc, digest, _ = chunk.split(' ', 2)
        need(str(i) == n and rc == '0' and 'test result: ok. 1 passed; 0 failed; 0 ignored;' in chunk, 'case result')
        full = [line[5:].split(' ... ')[0] for line in chunk.splitlines() if line.startswith('test cell::')]
        if full:
            need(any(f.split('::')[-1] == name.split('::')[-1] for f in full), 'test identity')
        rows.append([name, int(rc), digest, name.endswith('consumer_process_restart')])
    return rows


def suite(s, label):
    fail = label == 'keep'
    txt = log(s, 'rog-s144'+label, fail)
    script = (s/'keep144'/('build.py' if fail else 'fix.py')).read_bytes()
    src = script.decode()
    args = ast.literal_eval(one(r'^args=(.*)$', src))
    need("lib=['cargo','test',*args,'--lib']" in src and "lib+['--no-run']" in src, 'compile cmd')
    need("['cargo','clippy',*args,'--lib','--tests','--','-D','warnings']" in src, 'lint cmd')
    need("['--ignored']if case.endswith('consumer_process_restart')" in src, 'ignored')
    sel = ast.literal_eval(one(r'^sel=(.*)$', src))
    suffixes = ast.literal_eval(src.split('suffixes=', 1)[1].split('\ncodes=', 1)[0].replace("sel.split('::')[-1]", repr(sel.split('::')[-1])))
    trees = re.findall(r'^tree (\w{40}) 5694 36222$', txt, re.M)
    need(trees[0] == v['PREV'][1] and len(set(trees[2:])) == 1 and len(trees) >= 5, 'observed trees')
    obj = trees[-1]
    if fail:
        need('error: variable does not need to be mutable' in txt and '-D unused-mut' in txt, 'strict warning')
    else:
        need('terminal 0 ' + obj in txt and obj == v['TIP'][1], 'published bytes')
    h, roster, count = one(r'^ready '+label+r' \S+ (\w+) (\w+) (\d+)$', txt)
    steps = {}
    for name, key in [('format',label+'-format'), ('staged','staged-'+label), ('compile','build-'+label), ('lint',label+'-lint')]:
        rc, size, digest = one('^'+key+r' (\d+) (\d+) (\w+) ', txt)
        steps[name] = [int(rc), int(size), digest]
    edits = {p:[o,d] for p,o,d in re.findall(r'^edit (\S+) (\w+) (\w+)$', txt, re.M)}
    need(len(edits) == 6 and json.loads(one(r'^codes (.+)$', txt)) == [0]*29, 'execution set')
    return dict(tree=obj, exit=int(fail), steps=steps, physical=5694, index_only=36222, edits=edits,
        reason='unused_mut' if fail else None, launcher_sha256=sha(script), output_sha256=sha(txt.encode()),
        compile_argv=['cargo','test',*args,'--lib','--no-run'],
        lint_argv=['cargo','clippy',*args,'--lib','--tests','--','-D','warnings'],
        binary_sha256=h, roster_sha256=roster, roster_size=int(count), cases=cases(txt, label+'-case', suffixes))


def readback(s):
    text = log(s, 'rog-s148bep')
    script = (s/'redo148/bep52.py').read_bytes()
    names = ast.literal_eval(one(r'^sel134=(.*)$', script.decode()))
    need(re.findall(r'^tree (\w+) 5694 36222$', text, re.M) == [v['TIP'][1]]*2, 'readback tree')
    need('complete' in text and json.loads(one('^all '+v['TIP'][1]+' (.+)$', text)) == [0]*10, 'readback complete')
    return dict(tree=v['TIP'][1], exit=0, physical=5694, index_only=36222, launcher_sha256=sha(script),
        output_sha256=sha(text.encode()), binary_sha256=one(r'^binary \S+ (\w+)$', text),
        roster_sha256=one(r'^roster (\w+) \w+$', text), cases=cases(text, 'readback', names))


def prior(s):
    text = log(s, 'desktop-s106all96')
    rec = get(s/'native106/physical.json')
    need('complete '+rec['tree'] in text and rec['production_activation'] is False, 'older complete')
    phases = {}
    for key in ('check', 'build', 'tests'):
        argv = ast.literal_eval(one('^start '+key+' (.+)$', text))
        rc, events, sha256 = one('^result '+key+r' (\d+) (\d+) (\w+) ', text)
        need(rec['phases'][key]['log_sha256'] == sha256 and rec['phases'][key]['messages'] == int(events), 'events')
        phases[key] = dict(argv=argv, rc=int(rc), events=int(events), log_sha256=sha256)
    return dict(commit=rec['commit'], tree=rec['tree'], phases=phases, physical_binaries=rec['elf_count'],
                output_sha256=sha(text.encode()))


def compact(index, watched):
    """Expand every changed, registered or reviewed path and collapse unaffected siblings."""
    ancestors = {''}
    for path in watched:
        seq = path.split('/')
        ancestors.update('/'.join(seq[:i]) for i in range(1, len(seq)))
    stays, groups = {}, {}
    for path, entry in index.items():
        if path.rpartition('/')[0] in ancestors:
            stays[path] = entry
            continue
        parts = path.split('/')
        n = next(i for i in range(1, len(parts)) if '/'.join(parts[:i]) not in ancestors)
        groups.setdefault('/'.join(parts[:n]), {})['/'.join(parts[n:])] = entry
    for path, sub in groups.items():
        stays[path] = ['40000', git_tree(sub), len(sub)]
    need(git_tree(stays) == v['BASE'][1], 'compact tree')
    return stays


def capture(workspace):
    s = workspace/'stage96'
    base = {}
    for row in (workspace/'audit/chain_tree.tsv').read_text().splitlines():
        mode, typ, blob, _, path = row.split('\t')
        if typ == 'tree':
            continue
        need(typ == 'blob' and path not in base, 'source TSV')
        base[path] = [mode, blob, 1]
    need(git_tree(base) == v['BASE'][1], 'base tree')
    work = base.copy()
    changes = []
    for path, new, action, old in get(s/'inputs/delta.json'):
        need(not old and action in ('added', 'modified') and (path in base) == (action == 'modified'), 'first comparison')
        mode, before, _ = base.get(path, ['100644', None, 1])
        changes.append([path, mode, before, new])
        work[path] = [mode, new, 1]
    need(git_tree(work) == v['PAIR'][1], 'pair')
    history = [dict(name='base', commit=v['BASE'][0], tree=v['BASE'][1], previous=None, delta=[]),
               dict(name='pair', commit=v['PAIR'][0], tree=v['PAIR'][1], previous=list(v['BASE']), delta=changes)]
    previous = list(v['PAIR'])
    for name in v['TAGS'][2:]:
        cfg = get(s/(name+'-config.json'))
        pub = get(s/(name+'-published.json'))
        if name == 'keep144':
            need(pub == {**get(s/'keep144.json'), 'after': pub['dest']}, 'receipt')
        need(pub['idx'] == 0 and pub['after'] == pub['dest'] and [pub['parent'], pub['ancestor']] == previous, name)
        need(cfg['root'] == pub['tree'] and cfg['branch'] == pub['branch'], 'review branch')
        review = get(s/(name+'-review.json'))
        out = review['output']
        need(review['state'] == 'succeeded' and review['exit'] == 0 and
             'verified '+pub['dest']+' '+pub['tree'] in out, 'review ' + name)
        modes = [json.loads(line)['mode'] for line in out.splitlines() if line.startswith('{"result": "PASS"')]
        changes, files = [], {}
        for (p, local), (q, after) in zip(cfg['files'], pub['files'], strict=True):
            data = (workspace/local).read_bytes()
            need(p == q and oid('blob',data) == after and p+' '+after in out, 'file ' + p)
            mode, before, _ = work.get(p, ['100644', None, 1])
            need(mode == '100644' and before != after, 'change scope')
            changes.append([p, mode, before, after])
            files[p] = sha(data)
            work[p] = [mode, after, 1]
        need(git_tree(work) == pub['tree'], 'full tree '+name)
        history.append(dict(name=name, previous=previous, commit=pub['dest'], tree=pub['tree'], delta=changes,
                            verified_files=files, review=modes, review_sha256=sha(out.encode())))
        previous = [pub['dest'], pub['tree']]
    sources = {v['QUAL']: s/'clockproof131/register.json', v['CORPUS']: s/'inputs/corpus.json',
               v['USES']: workspace/'preflight'/v['USES']}
    registry = {}
    for p, filename in sources.items():
        raw = filename.read_bytes()
        need(oid('blob', raw) == work[p][1], 'registry ' + p)
        registry[p] = [work[p][1], sha(raw)]
    contract, corpus, gate = (get(sources[v[k]]) for k in ('USES', 'CORPUS', 'QUAL'))
    use_sources = {}
    for p, ref in contract['source_files'].items():
        data = (workspace/'preflight'/p).read_bytes()
        need(len(data) == ref['bytes'] and sha(data) == ref['sha256'] and oid('blob', data) == base[p][1], 'use ' + p)
        use_sources[p] = [base[p][1], sha(data)]
    native = get(s/'clockproof131/pair.json')['sources'][-1]
    need(native['tree'] == history[5]['tree'], 'gate snapshot')
    gate_sources = {}
    for p, digest in gate['source_sha256'].items():
        rec = native['files'][p]
        need(rec['sha256'] == digest, 'gate ' + p)
        gate_sources[p] = [rec['blob'], digest]
    watch = set(corpus['pinned_blobs']) | set(registry) | set(use_sources) | set(gate_sources)
    watch.update(p for row in history for p, *_ in row['delta'])
    watch.update(p for p in base if p.split('/')[-1] in v['LOCKS'])
    store = [workspace/dict(get(s/(tag+'-config.json'))['files'])[v['STORE']] for tag in ('cold133','keep144')]
    proof = dict(index=compact(base, watch), store_span=v['span'](*(f.read_bytes() for f in store)), registry=registry, pins=corpus['pinned_blobs'],
                 required=corpus['required_paths'], use_sources=use_sources,
                 uses={k:r['source_paths'] for k,r in contract['uses'].items()},
                 gate_source=native['commit'], gate_sources=gate_sources,
                 qualification=gate['qualification'], production_activation=gate['production_activation'],
                 status=corpus['status'])
    build = dict(intermediate=suite(s, 'keep'), current=suite(s, 'restore'), readback=readback(s), all_features=prior(s))
    return proof, history, build
