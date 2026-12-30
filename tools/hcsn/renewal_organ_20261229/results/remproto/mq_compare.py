"""Cross-check author JSON against fully decoded official Parquet. Totals only."""
from pathlib import Path
import sys,json,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
import mq_pq as p
from mq_pq import need
def ghrows(path):
    # Stream records one by one. Keep only bounded input and decoded record.
    r=json.JSONDecoder()
    with path.open(encoding='utf-8')as f:
        need(f.read(1)=='[')
        buf=''
        while True:
            buf=buf.lstrip()
            if buf.startswith(','):buf=buf[1:].lstrip()
            if buf.startswith(']'):break
            while True:
                try:z,end=r.raw_decode(buf);break
                except json.JSONDecodeError:
                    piece=f.read(65536);need(piece and len(buf)<=2**20);buf=(buf+piece).lstrip()
                    if buf.startswith(','):buf=buf[1:].lstrip()
                    if buf.startswith(']'):return
            yield z
            buf=buf[end:]
def shape(row):
    orig=row.pop('orig')
    for key,v in orig.items():
        if key in ('triples','triples_labeled'):key='orig_'+key
        row[key]=v
    if '6334_split'in row:row['split']=row.pop('6334_split')
    for edit in row['requested_rewrite']:
        for k in ('target_true','target_new'):
            fields=edit.pop(k)
            for j,v in fields.items():edit[k+'_'+j]=v
    return row
def check(base,name='CF3k'):
    path=Path(base)/('MQuAKE-Remastered-CF-'+name[2:]+'.json')
    want,bid={'CF3k':(21442137,'8d6db7d9d5fdc156bfd2a1192e16c2f43385bf5b'),
              'CF6334':(61711956,'1ce0fcd2b3b22103ac264853f13471cdee0e8026')}[name]
    need(path.stat().st_size==want and not path.is_symlink())
    git=hashlib.sha1(b'blob '+str(want).encode()+b'\0');h=hashlib.sha256()
    with path.open('rb')as f:
        for piece in iter(lambda:f.read(65536),b''):git.update(piece);h.update(piece)
    need(git.hexdigest()==bid)
    rows=p.read(base,name)
    comparisons={}
    n=0;whole=0
    for a,b in zip(ghrows(path),rows,strict=True):
        a=shape(a);n+=1
        common=set(a)&set(b)
        for k in sorted(common):
            comparisons[k]=comparisons.get(k,0)+int(a[k]==b[k])
        whole+=int(all(a[k]==b[k]for k in common))
    return dict(file=path.name,git_blob=bid,sha256=h.hexdigest(),n=n,all_common_field_exact=whole,byfield=comparisons)
if __name__=='__main__':
    print(json.dumps(check(Path(sys.argv[1]),sys.argv[2]),sort_keys=True))
