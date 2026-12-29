from pathlib import Path
import json,subprocess,hashlib
def need(condition,why):
    if not condition:raise ValueError(why)
def git_blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def load(k):return json.loads(Path(k+'.json').read_bytes())
def raw(h):
    b=Path('blobs',h+'.rs').read_bytes()
    need(git_blob(b)==h,'source')
    return b
a,b=load('direction0'),load('direction1')
need(a['merge']==b['merge']==load('base')['commit'] and a['u']==b['v'] and b['u']==a['v'],'branch tips')
def entries(x):
    d={f['filename']:f['sha']for f in x['files']if f['status'] in ('modified','added')}
    need(len(d)==len(x['files']),'shape')
    return d
main,private=entries(a),entries(b)
lib='codex-rs/hepta-agentd/src/lib.rs'
need(set(main)&set(private)=={lib},'overlap')
base=raw(load('base')['lib'])
ours=raw(private[lib])
theirs=raw(main[lib])
def inc(text):
    added=[ln for ln in text.splitlines(keepends=True) if ln not in base.splitlines(keepends=True)]
    need(b''.join(ln for ln in text.splitlines(keepends=True)if ln not in added)==base,'must be pure additions')
    return added
p,m=inc(ours),inc(theirs)
need(len(p)==6 and len(m)==9 and set(p).isdisjoint(m),'deltas')
need(p[0]==b'mod retained_selection;\n'and m[0]==b'mod research_joint_portfolio;\n','module identity')
def insert(data,before,payload):
    need(data.count(before)==1,'anchor')
    return data.replace(before,b''.join(payload)+before)
x=insert(ours,p[0],[m[0]])
x=insert(x,p[1],m[1:])
need([ln for ln in x.splitlines(keepends=True) if ln not in p+m]==base.splitlines(keepends=True),'base preservation')
need(all(x.splitlines(keepends=True).count(i)==1 for i in p+m),'unique exports')
f=Path('combined.rs')
if f.exists():need(f.read_bytes()==x,'content')
else:f.write_bytes(x)
changes={k:[h,git_blob(x)if k==lib else h]for k,h in main.items()if k.endswith('.rs')}
for h,_ in changes.values():raw(h)
need(len(changes)==9,'rust count')
print(json.dumps(dict(counts=[len(main),len(private)],conflicts=[lib],imports=list(map(bytes.decode,[p[0].strip(),m[0].strip()])),exports=[len(p)-1,len(m)-1],combined=git_blob(x),files=changes),indent=2,sort_keys=True))
