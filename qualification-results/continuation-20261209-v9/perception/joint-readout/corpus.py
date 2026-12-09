"""Repository owner creates a label-free body representation and separate group-disjoint label cuts."""
import collections,hashlib,json,os,random,re,subprocess,time,zlib
from pathlib import Path
S=Path(__file__).resolve().parent
CRATES=('hepta-learning-ledger','hepta-supervisor','hepta-ndu','hepta-intelligence-eval')
COMMIT='ff4c97204c76e87974c913ef6dcc5b47cd1bef53'
TREE='f39fc3c69648ebe8ff5eaed4f4ca3b3de229c03a'
LEX=re.compile(r'//[^\n]*|/\*|(?:b?r|cr)(?P<h>\#{0,128})"|(?:b|c)?"(?:\\.|[^"\\])*"|(?:b)?\'(?:\\.|[^\'\n])\'|[A-Za-z_][A-Za-z_0-9]*|;',re.S)
COMMENTS=re.compile(r'/\*|\*/')
PARTS=re.compile(r'[A-Z]+(?=[A-Z][a-z]|$)|[A-Z]?[a-z]+|[0-9]+')
DROP=set('hepta codex agent agentd contract contracts memory neuron crate self super pub fn impl use mod struct enum derive async await move let as for else extern true false if match in mut ref return str trait type unsafe where while loop static const option some none ok err from into new not is and or u i vec result'.split())
DROP.update(part for crate in CRATES for part in crate.split('-'))
def enc(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def write(p,x):
    with p.open('xb') as f:f.write(enc(x));f.flush();os.fsync(f.fileno())
    return sha(p.read_bytes())
def load(p):return json.loads(p.read_bytes())
def tokens(b):
    src=b.decode('utf8');i=0;skip_use=False;out=[]
    while (m:=LEX.search(src,i)) is not None:
        token=m[0];i=m.end()
        if token=='/*':
            depth=1
            while depth:
                s=COMMENTS.search(src,i)
                if not s:raise ValueError('unterminated comment')
                depth+=1 if s[0]=='/*' else -1;i=s.end()
            continue
        if m['h'] is not None:
            end='"'+m['h'];i=src.find(end,i)
            if i<0:raise ValueError('unterminated raw string')
            i+=len(end);continue
        if token.startswith('//') or '"' in token or "'" in token:continue
        if token==';':skip_use=False;continue
        if token=='use':skip_use=True;continue
        if skip_use:continue
        for sub in PARTS.findall(token):
            sub=sub.lower()
            if len(sub)>=2 and sub not in DROP and not sub.isdigit():out.append(sub)
    return out
def main():
    out=S/'corpus';out.mkdir();(out/'public').mkdir();(out/'owner').mkdir()
    r=Path.home()/'hepta-gen3-reception-actual-fixture-repair-projection-20261209-v1/projection.git'
    git=['/usr/bin/git','--git-dir',str(r)];assert subprocess.check_output(git+['rev-parse',COMMIT+'^{tree}'],text=True).strip()==TREE
    rows={};docs={};groups_by_class={};dedup=[];seed=(S/'SPLIT-SEED.bin').read_bytes()
    t=time.monotonic_ns();cpu=time.process_time_ns();batch=subprocess.Popen(git+['cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    for label,crate in enumerate(CRATES):
        pre='codex-rs/'+crate+'/src/';entries=subprocess.check_output(git+['ls-tree','-rz',COMMIT,'--',pre]).split(b'\0');groups=set()
        for row in sorted(i for i in entries if i):
            meta,raw_path=row.split(b'\t',1);mode,typ,oid=meta.split();name=raw_path.decode();short=name[len(pre):]
            if mode!=b'100644' or typ!=b'blob' or not short.endswith('.rs') or 'test' in name or short=='lib.rs':continue
            batch.stdin.write(oid+b'\n');batch.stdin.flush();head=batch.stdout.readline().split();body=batch.stdout.read(int(head[2]));assert batch.stdout.read(1)==b'\n' and head[0]==oid
            assert hashlib.sha1(b'blob '+str(len(body)).encode()+b'\0'+body).hexdigest()==oid.decode()
            ds=sha(body)
            if ds in docs:dedup.append(dict(name=name,digest=ds));continue
            g=short.split('/')[0] if '/' in short else short[:-3].split('_')[0]
            groups.add(g);ts=tokens(body);counts=collections.Counter(ts)
            grams=sorted(set(zlib.crc32(' '.join(ts[j:j+5]).encode()) for j in range(max(len(ts)-4,0))))[:128]
            docs[ds]={'identifiers':dict(counts),'bytes':len(body),'shingle_sketch':grams}
            rows[ds]=dict(group=g,label=label,path=name,git_blob=oid.decode())
        gs=sorted(groups);random.Random(hashlib.sha256(seed+crate.encode()).digest()).shuffle(gs);n=max(2,len(gs)//5)
        assert 2*n<len(gs);groups_by_class[crate]={'confirm':gs[:n],'validation':gs[n:2*n],'train':gs[2*n:]}
        for row in rows.values():
            if row['label']==label:row['split']=next(k for k,v in groups_by_class[crate].items() if row['group'] in v)
    batch.stdin.close();assert batch.wait()==0
    p=write(out/'public'/'FEATURE-INPUTS.json',docs);q=write(out/'owner'/'IDENTITIES.json',rows)
    for part in ['train','validation','confirm']:
        cut={k:{'label':v['label'],'group':v['group']} for k,v in rows.items() if v['split']==part}
        write(out/'owner'/(part+'-labels.json'),cut)
    review=dict(source=COMMIT,tree=TREE,public=p,owner=q,groups=groups_by_class,exact_duplicates=dedup,corpus_files=len(rows),corpus_bytes=sum(x['bytes'] for x in docs.values()),wall_ns=time.monotonic_ns()-t,cpu_ns=time.process_time_ns()-cpu)
    print('INVENTORY',write(out/'MANIFEST.json',review),len(rows),flush=True)
if __name__=='__main__':main()
