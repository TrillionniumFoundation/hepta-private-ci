"""Check 48 commits of public research deltas against an offline Git object database."""
from pathlib import Path
from hashlib import sha256,sha1
from collections import Counter
import ast,json,subprocess,sys,gzip
ROOT=Path(__file__).resolve().parent

def need(ok,why):
    if not ok:raise ValueError(why)

def inspect(m,reader):
    records={}
    types=Counter()
    status=Counter()
    failures=[]
    checked=Counter()
    used=set()
    for name,oid,kind,adds in m['changes']:
        need(kind in ('modified','added') and name not in used and len(oid)==40,'path')
        used.add(name)
        status[kind]+=1
        b=reader(oid)
        need(sha1(b'blob %d\0'%len(b)+b).hexdigest()==oid,name)
        records[oid]=[len(b),sha256(b).hexdigest()]
        ext=Path(name).suffix
        types[ext]+=1
        try:
            if ext=='.py':
                ast.parse(b)
                checked['ast']+=1
            if ext=='.json':
                json.loads(b)
                checked['json']+=1
            if ext in ('.jsonl','.ndjson'):
                for line in b.splitlines():
                    if line.strip():
                        json.loads(line)
                        checked['json_lines']+=1
            if ext=='.gz':
                raw=gzip.decompress(b)
                checked['gzip']+=1
                checked['unpacked_bytes']+=len(raw)
            elif ext not in ('.o','.so'):
                b.decode('utf8')
                checked['utf8']+=1
        except Exception as e:
            failures.append([name,type(e).__name__])
    return dict(commits=m['commits'],source=m['from'],target=m['to'],extensions=dict(types),
        status=dict(status),formats=dict(checked),paths=len(used),objects=len(records),
        distinct_bytes=sum(row[0] for row in records.values()),failures=failures,
        index_sha256=sha256(json.dumps(records,sort_keys=True,separators=(',',':')).encode()).hexdigest())

def offline(path,entries):
    def git(*args):
        return subprocess.check_output(['git',*args],cwd=path)
    out=[]
    for m in entries:
        old,new=m['from'],m['to']
        need(int(git('rev-list','--count',old+'..'+new))==m['commits'],'commit range')
        rows=git('diff','--raw','--no-abbrev','--no-renames','-z',old,new).split(b'\0')
        need(rows.pop()==b'' and len(rows)%2==0,'diff structure')
        observed={rows[i+1].decode():rows[i].decode().split()[3] for i in range(0,len(rows),2)}
        need(observed=={r[0]:r[1] for r in m['changes']},'exact Git diff')
        out.append(inspect(m,lambda oid:git('cat-file','blob',oid)))
    return out

def catalog(entries,reader):
    path="research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_copy_catalog_v1/PUBLICATION_MANIFEST_V1.json"
    index={n:s for m in entries for n,s,k,a in m['changes']}
    need(len(index)==sum(len(m['changes']) for m in entries),'one change per path')
    need(all(x[2]=='added' for m in entries for x in m['changes']),'additions')
    manifest=json.loads(reader(index.pop(path)))
    rows=manifest['files']
    need(len(index)==len(rows)==manifest['file_count_excluding_manifest']==796,'coverage')
    seen=set()
    count=0
    for item in rows:
        name=item['relative_path']
        need(name not in seen and index[name]==item['git_blob_sha1'],'index')
        seen.add(name)
        b=reader(index[name])
        need(len(b)==item['bytes'] and sha256(b).hexdigest()==item['sha256'],'content')
        count+=len(b)
    need(count==manifest['total_bytes_excluding_manifest'],'size')
    return dict(paths=len(index),bytes=count,objects=len(set(index.values())))

if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('expected local repository root')
    d=json.loads((ROOT/'main_delta_catalog.json').read_bytes())
    observed=offline(sys.argv[1],d['ranges'])
    need(observed==d['findings'],'receipt mismatch')
    need(catalog(d["ranges"],lambda s:subprocess.check_output(["git","cat-file","blob",s],cwd=sys.argv[1]))==d["publication"],"cross-check")
    print(json.dumps(observed,indent=2,sort_keys=True))
