"""Check one commit of public research deltas against an offline Git object database."""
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

if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('expected local repository root')
    d=json.loads((ROOT/'main_delta_calibration.json').read_bytes())
    observed=offline(sys.argv[1],d['ranges'])
    need(observed==d['findings'],'receipt mismatch')
    print(json.dumps(observed,indent=2,sort_keys=True))
