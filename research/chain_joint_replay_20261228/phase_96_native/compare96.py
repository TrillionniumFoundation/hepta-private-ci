"""Reconstruct the recorded tree pair using the audit snapshot or two pinned Git revisions."""
import argparse, collections, hashlib, json, os, re, subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAIN = ("660e56ddb933c9a30740599d86ea932d07dc6f5e", "2cf04cbc100c84c59eb8c834532816dcbf116673")
PAIR = ("8115db44df8d1cec656fb28747a6bb71441ca83b", "eb96facb236a5fb3fdd6858ac4656746789ffbfd")
SPEC = 'config/pon/pq-cross-branch-corpus-v1.json'
def need(ok, why):
    if not ok:
        raise ValueError(why)

def oid(kind, data):
    return hashlib.sha1(kind + b' ' + str(len(data)).encode() + b'\0' + data).hexdigest()

def tree(entries):
    sub = {}
    for p, (mode, h) in entries.items():
        need(mode in ('100644', '100755', '120000') and re.fullmatch('[a-f0-9]{40}', h), 'Git entry')
        d = sub
        *parents, name = p.encode().split(b'/')
        for part in parents:
            d = d.setdefault(part, {})
        need(name not in d and name, 'unique leaf')
        d[name] = mode, h
    def walk(d):
        items = []
        for k, v in d.items():
            directory = isinstance(v, dict)
            mode, h = ('40000', walk(v)) if directory else v
            items.append((k + (b'/' if directory else b''), mode.encode() + b' ' + k + b'\0' + bytes.fromhex(h)))
        return oid(b'tree', b''.join(raw for _,raw in sorted(items)))
    return walk(sub)

def entries(tsv, delta):
    first = {}
    for line in tsv.read_text().splitlines():
        mode, t, h, size, p = line.split('\t')
        if t == 'tree':
            continue
        need(t=='blob' and p not in first,'duplicate or non-blob')
        first[p] = mode, h
    second = first.copy()
    seen = set()
    for p, h, action, old in delta:
        need(p not in seen and not old and action in ('added','modified'), 'delta scope')
        need((p in first)==(action=='modified'), 'base membership')
        seen.add(p)
        second[p] = first[p][0] if p in first else '100644', h
    return first, second

def git(repo, *args):
    return subprocess.run(['git','-C',str(repo),*args],check=True,stdout=subprocess.PIPE,
        env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_TERMINAL_PROMPT':'0'}).stdout

def listed(repo, sha):
    rows = {}
    for item in git(repo, 'ls-tree','-r','-z',sha).rstrip(b'\0').split(b'\0'):
        meta,name = item.decode().split('\t',1)
        mode,t,h = meta.split()
        need(t=='blob' and name not in rows,'tree record')
        rows[name] = mode,h
    return rows

def report(a,b,raw):
    for table,(commit,root) in [(a,MAIN),(b,PAIR)]:
        observed=tree(table)
        need(observed==root, f'tree for {commit}: {observed}')
        need(table[SPEC]==('100644',oid(b'blob',raw)), 'same source manifest')
    d=json.loads(raw)
    pins=d['pinned_blobs']
    required=set(d['required_paths'])
    need(len(pins)==2613 and len(required)==len(d['required_paths'])==2517 and required<=set(pins),'manifest layout')
    need(d['status']=='research-only-hold-no-go','original research status')
    changed={p for p in set(a)|set(b) if a.get(p)!=b.get(p)}
    def count(c):
        return dict(sorted(collections.Counter(p.split('/')[0]for p in c).items()))
    def review(table):
        missing=set(pins)-set(table)
        different={p for p in pins.keys() & table.keys() if pins[p]!=table[p][1]}
        return missing,different,dict(tracked=len(table),docs=sum(p.startswith('docs/') and p.endswith('.md') for p in table),
            matched=len(pins)-len(different)-len(missing),missing=len(missing),different=len(different),by_area=count(different),
            required_different=len(required&different),required_missing=len(required&missing))
    ma,da,ra=review(a)
    mb,db,rb=review(b)
    need(not (ma|mb) and da<=db and not da&changed,'pair drift classification')
    need(da=={p for p in db if p.startswith('evidence/')},'inherited evidence')
    need(all(p in changed for p in db-da),'candidate delta')
    need(len(a)==41872 and len(b)==41915 and len(changed)==82,'pair counts')
    new=[dict(path=k,recorded=pins[k],baseline=a[k][1],candidate=b[k][1])for k in sorted(db-da)]
    inherited=[[k,pins[k],a[k][1]]for k in sorted(da)]
    return dict(scope='tracked path and Git object identity only',base=dict(commit=MAIN[0],tree=MAIN[1],**ra),
        candidate=dict(commit=PAIR[0],tree=PAIR[1],**rb),manifest=dict(file=SPEC,blob=oid(b'blob',raw),
        pins=len(pins),required=len(required)),changed_paths=len(changed),added=len(set(b)-set(a)),
        changed_pins=new,inherited_evidence_count=len(da),inherited_evidence_groups=dict(sorted(collections.Counter(p.split('/')[1] for p in da).items())),
        inherited_rows_sha256=hashlib.sha256(json.dumps(inherited,separators=(',',':')).encode()).hexdigest(),
        production=False,qualification='HOLD_NO_GO',legacy_manifest_modified=False)
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--repo',type=Path)
    ap.add_argument('--check',type=Path)
    args=ap.parse_args()
    if args.repo:
        a,b=[listed(args.repo,c)for c in (MAIN[0],PAIR[0])]
        raw=git(args.repo,'cat-file','blob',PAIR[0]+':'+SPEC)
    else:
        a,b=entries(HERE.parent/'audit/chain_tree.tsv',json.loads((HERE/'inputs/delta.json').read_bytes()))
        raw=(HERE/'inputs/corpus.json').read_bytes()
    r=report(a,b,raw)
    out=(json.dumps(r,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode()
    if args.check:
        need(out==args.check.read_bytes(),'comparison differs')
        print('PASS',hashlib.sha256(out).hexdigest(),r['inherited_evidence_count'],len(r['changed_pins']))
    else:
        print(out.decode(),end='')
if __name__=='__main__':
    main()
