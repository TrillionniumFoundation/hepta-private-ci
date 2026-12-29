"""Re-read local source and receipts only. No jobs or network operations."""
import ast
import hashlib
import json
import re
import runpy
from pathlib import Path


def need(cond, why):
    if not cond:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def get(p):
    return json.loads(p.read_bytes())


def one(pat, text):
    hits = re.findall(pat, text, re.M)
    need(len(hits)==1, pat)
    return hits[0]


def git_proof(stage, projection, targets):
    api = runpy.run_path(str(stage/'bind146/verify.py'))
    proof, history, _ = api['envelope']()
    index = api['replay'](proof['index'],history)['archive96']
    tree = api['git_tree']
    paths = [p for c,kind,n,p,_,_ in projection['all_targets'] if kind=='test' and n in targets]
    need(len(paths) == len(targets) == 7 and set(paths) <= set(index), 'targets')
    paths += ['trillionnium/Cargo.toml','trillionnium/Cargo.lock']
    paths += ['trillionnium/crates/'+c+'/Cargo.toml' for c in ['trnm-pon-node','trnm-data-availability','trnm-crypto-primitives']]
    parents = {''}
    for name in paths:
        bits=name.split('/')
        parents.update('/'.join(bits[:i]) for i in range(1,len(bits)))
    short, grouped = {}, {}
    for p, entry in index.items():
        if p.rpartition('/')[0] in parents:
            short[p]=entry
        else:
            bits=p.split('/')
            i=next(i for i in range(1,len(bits)) if '/'.join(bits[:i]) not in parents)
            grouped.setdefault('/'.join(bits[:i]),{})['/'.join(bits[i:])]=entry
    for p,items in grouped.items():
        short[p]=['40000',tree(items),sum(e[2]for e in items.values())]
    need(tree(short)==projection['tree'], 'compact source')
    return dict(index=short, source_blobs={p:index[p][1] for p in paths})


def capture(stage):
    source = stage/'extra136'
    initial = stage/'native106'
    before = get(stage/'nativefull130-published.json')
    held = get(stage/'retention138-published.json')
    need(before['after']==before['dest']==held['parent'] and held['after']==held['dest'], 'earlier receipts')
    api = runpy.run_path(str(stage/'bind146/verify.py'))
    previous = {}
    for phase in ('nativefull130','retention138'):
        cfg = get(stage/(phase+'-config.json'))
        pub = get(stage/(phase+'-published.json'))
        need(cfg['parent']==pub['parent'] and cfg['branch']==pub['branch'], 'archive context')
        for (name, local), (path, blob) in zip(cfg['files'],pub['files'],strict=True):
            need(name==path and api['oid']('blob',(stage.parent/local).read_bytes())==blob, 'archive object '+name)
        previous[phase]=dict(commit=pub['dest'],tree=pub['tree'],
           files={Path(p).name:h for p,h in pub['files']},folder=pub['files'][0][0].rsplit('/',1)[0])
    names = ['projection.json','physical.json','calls.json','ledger.jsonl','outputs.log','again.log','sources.json']
    old = {}
    for name in names:
        raw=(initial/name).read_bytes()
        need(raw==(stage/'retention138'/name).read_bytes(), 'unchanged old bytes')
        old[name]=raw.decode()
    retention=get(stage/'retention138/retention.json')
    need(retention['build']==before['dest'] and retention['old_executables_found']==retention['extension_invocations']==0, 'retention observation')
    full=get(initial/'physical.json')
    targets=set()
    for name,v in get(initial/'calls.json').items():
        if name.endswith('records.jsonl'):
            targets.update(full['harness'][json.loads(t)[1]['name']]['target'][2]for t in v.splitlines())
    git=git_proof(stage, get(initial/'projection.json'), targets)
    files = {'all.json': (source/'all.json').read_bytes(), 'rebuild.json':(source/'rebuild.json').read_bytes(),
             'repeat160.json':(source/'repeat160.json').read_bytes()}
    runs = {}
    for tag, state in [('136native','failed'),('136inspect','succeeded'), ('138build','succeeded'),
                       ('142native','failed'),('152scope','succeeded'), ('152direct','succeeded'), ('160repeat','succeeded')]:
        item = get(stage/'logs'/('desktop-s'+tag+'-'+state+'.json'))
        out=item['output']
        if tag=='136inspect':
            need(retention['output'].strip() in out, 'old inspection')
        need(item['state']==state and item['exit']==int(state=='failed'), 'outer status')
        script=(stage/'runs'/('desktop-s'+tag+'.py')).read_bytes()
        # Keep stdout including failures. Remove host paths, free storage and the private branch.
        out2=re.sub(r'<HOME>/[^\s"]*?/', '<WORK>/', out)
        out2=re.sub(r'<WORK>/pon-joint-\S+?/', '<WORK>/', out2)
        out2=re.sub(r'\b[0-9a-f]{4,12}-[0-9a-f]{4}/step106/', '<WORK>/step106/', out2)
        out2=re.sub(r'("branch":\s*)"[^"]+"', r'\1"<BRANCH>"', out2)
        out2=re.sub(r'(?m)^(space|remain|folder True True) [0-9]+',r'\1 <FREE_BYTES>',out2)
        runs[tag]=dict(exit=item['exit'],state=state,stdout=out2,stdout_sha256=sha(out.encode()),
                       launcher_sha256=sha(script))
        if tag=='142native':
            lines=script.decode().splitlines()
            runs[tag]['preflight_source']={str(i):lines[i-1]for i in [60,62,63,64,66,72,73,74,75]}
            need('45813bb7fe7320267686f114122e2c6141b837704f8194a96dbe0504691eefaf' in script.decode(),'138 reference')
        if tag=='152scope':
            need('45813bb7fe7320267686f114122e2c6141b837704f8194a96dbe0504691eefaf' in script.decode(),'scope pin')
    launchers={}
    for name in ['combined152.py','repeat160.py']:
        script=(source/name).read_bytes()
        text=script.decode()
        key='152direct' if name=='combined152.py' else '160repeat'
        need(text in (stage/'runs'/('desktop-s'+key+'.py')).read_text(), 'actual program')
        launchers[name]=dict(sha256=sha(script),selections=ast.literal_eval(one('^tests=(.*)$',text)),
            tree=one("^candidate='([0-9a-f]+)'$",text),provider=one("^h='([0-9a-f]+)'$",text),
            vault_checks=all(x in text for x in ['assert before==after', 'executable(vault/item', 'assert executable(cli)==rec','assert check()==candidate']))
    need('shutil.copyfileobj(src,save)' in (source/'combined152.py').read_text(), 'retention copy')
    need(sha(files['rebuild.json']) in (source/'repeat160.py').read_text(), 'reuse id')
    data = dict(earlier=previous,launchers=launchers, locked_build_sha256=get(initial/'projection.json')['lock'],
                scope='source and selected functional receipts only', production_activation=False)
    return dict(old=old, git=git, sources=data, runs=runs), files
