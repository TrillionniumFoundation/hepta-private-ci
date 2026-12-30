"""Check the six-commit audit offline. No remote fetch, checkout or source imports."""
import argparse
import ast
from collections import Counter
import csv
import difflib
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
BASE = '9665106b544c28e3c32345b34993aaf3250e19b0'
HEAD = 'fc44989916a2832869db235845924ad403825b2d'
PRIOR = 'd00e4c13b34ac523e8989f199e893b84dafde09f'
PREFIX = 'research/ndu_portfolio_continuation_20261229/'
SOURCES = {'.py','.md','.rs','.hia','.hepta'}
TOKENS = ('hcsn','theta','pft','hia','rsi','neuron','cell')
A = PREFIX + 'approximate_belief_policy_v1/'
B = PREFIX + 'belief_ndu_control_v2/'


def ensure(cond, reason):
    if not cond:
        raise ValueError(reason)


def blob(raw):
    return hashlib.sha1(b'blob '+str(len(raw)).encode('ascii')+b'\0'+raw).hexdigest()


def facts(path, raw):
    text = raw.decode('utf-8')
    suffix = Path(path).suffix
    if suffix == '.py':
        ast.parse(text)
    if suffix == '.json':
        json.loads(text)
    low = text.lower()
    return {
        'bytes':len(raw), 'sha256':hashlib.sha256(raw).hexdigest(),
        'after':blob(raw), 'lines':len(raw.splitlines()),
        'hcsn':low.count('hcsn'), 'theta':low.count('theta')+low.count('θ'),
        'pft':len(re.findall(r'\bpft\b|parameter field', low)),
        **{k:len(re.findall(r'(?<![a-z])'+k+r'(?![a-z])', low))
           for k in ('hia','rsi','neuron','cell')},
    }


def stats(rows):
    return {'paths':len(rows),'blobs':len({r['after'] for r in rows}),
            'bytes':sum(r['bytes'] for r in rows),'lines':sum(r['lines'] for r in rows),
            'files_by_extension':dict(Counter(Path(r['path']).suffix for r in rows)),
            'matching_files':{k:sum(r[k]>0 for r in rows) for k in TOKENS}}


def summary(rows):
    return {'all':stats(rows),
            'same_scope':stats([r for r in rows if Path(r['path']).suffix in SOURCES]),
            'packages':{p.split('/')[-2]:stats([r for r in rows if r['path'].startswith(p)])
                        for p in (A,B)}}


def audit_bytes(d, get):
    body = {}
    for row in d['files']:
        path = row['path']
        raw = get(row['after'])
        ensure(all(row[k] == v for k,v in facts(path,raw).items()), 'changed content: '+path)
        body[path] = raw
    for row in d['references']:
        path = row['relative_path']
        raw = get(row['git_blob_sha1'])
        ensure(blob(raw)==row['git_blob_sha1'] and len(raw)==row['bytes'] and
               hashlib.sha256(raw).hexdigest()==row['sha256'], 'prior dependency')
        body[path] = raw

    def pin(field,path):
        raw = body[path]
        ensure((len(raw),blob(raw),hashlib.sha256(raw).hexdigest()) ==
               (field['bytes'],field['git_blob_sha1'],field['sha256']), 'reference mismatch')

    manifest_path = A+'PUBLICATION_MANIFEST_V1.json'
    m = json.loads(body[manifest_path])
    ensure(m['approved_base']==BASE and not m['science_execution'], 'publication status')
    listed = {r['relative_path'] for r in m['files']}
    ensure(listed == {r['path'] for r in d['files']} - {manifest_path}, 'publication paths')
    ensure(len(listed)==len(m['files'])==m['file_count_excluding_manifest']==30, 'listed count')
    ensure(sum(len(body[p]) for p in listed)==m['total_bytes_excluding_manifest']==183090,'listed bytes')
    for r in m['files']:
        pin(r,r['relative_path'])
    refs = json.loads(body[A+'BELIEF_REFERENCE_MAP_V1.json'])['originals']
    old = set()
    for orig in refs:
        if orig['published_paths']:
            for p in orig['published_paths']:
                ensure(p in listed,'publication map')
                pin(orig,p)
        else:
            prev = orig['existing_immutable_reference']
            ensure(prev['commit']==BASE,'reference version')
            old.add(prev['relative_path'])
            pin(prev,prev['relative_path'])
            pin(orig,prev['relative_path'])
    ensure(len(refs)==23 and old=={r['relative_path'] for r in d['references']},'references')
    for path, field, n in (
        (B+'reviews/v1/INDEPENDENT_MATH_REVIEW_V1.json','checks',28),
        (B+'reviews/v2/DELTA_REVIEW_V2.json','checks',6),
        (A+'reviews/independent/INDEPENDENT_MATH_REVIEW_V1.json','findings',30),
    ):
        ensure(len(json.loads(body[path])[field])==n,'review checks')
    for path in (B+'reviews/root/ROOT_SOURCE_ACCEPTANCE_V2.json',
                 A+'reviews/root/ROOT_SOURCE_ACCEPTANCE_V1.json'):
        r = json.loads(body[path])
        ensure(r['status']=='ACCEPT_REVIEWED_SYMBOLIC_SOURCE' and
               not r['numerical_execution_authorized'] and
               all(r[k]==0 for k in ('filter_calls','model_calls','root_solves','media_reads')),
               'source-only review scope')
    old_name, new_name = 'BELIEF_NDU_CONTROL_V1_ZH.md','BELIEF_NDU_CONTROL_V2_ZH.md'
    before = body[B+'history/v1/'+old_name].decode()
    after = body[B+new_name].decode()
    patch = ''.join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),
                                        fromfile=old_name,tofile=new_name))
    ensure(body[B+'V1_TO_V2_DEFINITION_DIFF.patch']==patch.encode(), 'V2 exact diff')
    formulas = lambda s: re.findall(r'\\\[(.*?)\\\]',s,re.S)
    ensure(formulas(before) and formulas(before)==formulas(after),'displayed formulas')


def prior_ids(file, raw):
    rows = list(csv.DictReader(io.StringIO(raw.decode()),delimiter='\t',quoting=csv.QUOTE_NONE))
    out = {r['git_blob'] for r in rows if r['git_blob'] and
           (not file.startswith('delta97_') or Path(r['path']).suffix in SOURCES)}
    ensure(all(re.fullmatch('[0-9a-f]{40}',v) for v in out),'old ids')
    return len(rows),out


def check_prior(d, get):
    seen = set()
    for p,rec in d['indices'].items():
        raw = get(p,rec['sha'])
        ensure(blob(raw)==rec['sha'],'prior index bytes: '+p)
        rows,ids = prior_ids(p,raw)
        ensure((rows,len(ids))==(rec['rows'],rec['eligible']), 'prior panel: '+p)
        seen.update(ids)
    ensure(len(seen)==16727 and not seen.intersection(r['after'] for r in d['files']),
           'prior overlap')


def git(repo,*args):
    env = dict(os.environ, GIT_NO_LAZY_FETCH='1',GIT_NO_REPLACE_OBJECTS='1',
               GIT_OPTIONAL_LOCKS='0',GIT_TERMINAL_PROMPT='0')
    return subprocess.check_output(['git','-C',str(repo),*args],env=env)


def check_repo(d,repo):
    def ident(rev):
        return git(repo,'rev-parse','--verify',rev).decode().strip()

    def tree(sha):
        if sha is None:
            return {}
        entries = {}
        for line in git(repo,'ls-tree','-z',sha).split(b'\x00'):
            if line:
                info,name = line.split(b'\t',1)
                entries[name.decode()] = tuple(info.decode().split())
        return entries

    actual = []
    changes = {}
    def walk(path,old,new):
        a,b = tree(old),tree(new)
        names = sorted(a.keys() | b.keys())
        diff = [q for q in names if a.get(q)!=b.get(q)]
        actual.append(dict(path=path,base=old,head=new,bsize=len(a),hsize=len(b),
                           shared=len(names)-len(diff),changed=len(diff)))
        for q in diff:
            loc = (path+'/' if path else '')+q
            ensure(q in b,'unexpected deletion')
            mode,kind,h = b[q]
            if kind=='tree':
                walk(loc,a[q][2] if q in a else None,h)
            else:
                ensure(kind=='blob' and q not in a, 'unexpected non-addition')
                changes[loc] = (mode,h)

    walk('',ident(BASE+'^{tree}'),ident(HEAD+'^{tree}'))
    ensure(actual==d['trees'],'tree boundary')
    ensure(changes=={r['path']:(r['mode'],r['after']) for r in d['files']},'complete diff')
    for r in d['references']:
        ensure(ident(BASE+':'+r['relative_path'])==r['git_blob_sha1'],'dependency')
    for rec in d['chain']:
        sha = rec['sha']
        ensure(ident(sha+'^{tree}')==rec['tree'] and
               git(repo,'show','-s','--format=%P',sha).decode().strip()==rec['parent'],'parents')
        delta = git(repo,'diff-tree','--no-commit-id','--no-renames','-r','--name-status',
                    '-z',rec['parent'],sha).decode().strip('\x00').split('\x00')
        ensure(delta[::2]==['A']*len(delta[1::2]) and
               sorted(delta[1::2])==sorted(r['path'] for r in d['files'] if r['commit']==sha),
               'intermediate delta')


def verify(d):
    ensure(d['base']==BASE and d['head']==HEAD and d['prior_ref']==PRIOR,'revisions')
    chain = d['chain']
    ensure(len(chain)==6 and chain[-1]['sha']==HEAD,'chain')
    for prev,cur in zip([BASE]+[c['sha'] for c in chain[:-1]], chain):
        ensure(cur['parent']==prev and cur['parents']==1,'parent chain')
    rows = d['files']
    ensure(len(rows)==len({r['path'] for r in rows})==len({r['after'] for r in rows})==31,
           'unique paths and blobs')
    ensure(all(r['path'].startswith((A,B)) and r['before'] is None and
               re.fullmatch('[0-9a-f]{40}',r['after']) and
               re.fullmatch('[0-9a-f]{64}',r['sha256']) for r in rows),'path facts')
    ensure([sum(r['commit']==c['sha'] for r in rows) for c in chain]==[6,6,6,3,6,4],'groups')
    ensure(summary(rows)==d['summary'] and sum(r['bytes'] for r in rows)==217826,'totals')
    ensure(len(d['trees'])==14 and len(d['indices'])==56 and len(d['references'])==5,'scope')
    ensure(d['prior_union']==16727 and d['prior_overlap']==0,'prior')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',type=Path,help='complete local Git history for both endpoints')
    parser.add_argument('--objects',type=Path,help='raw blob bytes named by ID, including 5 prior dependencies')
    parser.add_argument('--prior',type=Path,help='prior audit directory with 56 TSV manifests')
    args = parser.parse_args()
    d = json.loads((HERE/'audit_follow.json').read_bytes())
    verify(d)
    if args.repo:
        check_repo(d,args.repo)
    if args.repo or args.objects:
        audit_bytes(d,lambda obj:(args.objects/obj).read_bytes() if args.objects else
                    git(args.repo,'cat-file','blob',obj))
    if args.prior:
        check_prior(d,lambda name,obj:(args.prior/name).read_bytes())
    print(json.dumps(dict(index=True,trees=bool(args.repo),bytes=bool(args.repo or args.objects),
                          prior=bool(args.prior),summary=d['summary']),sort_keys=True))


if __name__=='__main__':
    main()
