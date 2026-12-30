"""Cross-check snapshot arithmetic and optionally read three pre-existing branch mirrors."""
from pathlib import Path
from collections import Counter
import json,csv,hashlib,sys
BASE=Path(__file__).resolve().parent
def need(x):
    if not x:raise ValueError('audit mismatch')
def tsv(p):
    with p.open(encoding='utf8',newline='') as f:yield from csv.DictReader(f,delimiter='\t')
def oid(raw):return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
def main(checkouts):
    meta=json.loads((BASE/'UPDATES.json').read_bytes())
    a,b=[{r['branch']:r['commit'] for r in tsv(p/'HEADS.tsv')} for p in (BASE.parent/'history_audit',BASE)]
    need(len(a)==264 and len(b)==265 and not set(a)-set(b))
    changed=sorted([k,a.get(k),v] for k,v in b.items() if a.get(k)!=v)
    need(changed==sorted(meta['changed']) and len(changed)==4)
    checkouts=checkouts or [None]*3
    text=other=vol=0
    for short,row,root in zip(('ren','gnd','itg'),meta['archives'],checkouts,strict=True):
        need(row['ref'] in b.values())
        paths={}
        tags=Counter()
        for f in sorted(BASE.glob(short+'_*.tsv')):
            for t in tsv(f):
                name=t['path']
                need(name not in paths and not Path(name).is_absolute() and '..' not in Path(name).parts)
                tags.update(set(t['topics'].split(','))-{''})
                paths[name]=(int(t['bytes']),t['git_blob'])
        text+=len(paths)
        need(tags==row['topics'] and len(paths)==row['utf8'] and sum(n for n,_ in paths.values())==row['text_bytes'])
        for name,n,blob,ok,dig,*_ in row['other']:
            need(ok=='ok' and name not in paths and len(dig)==64)
            paths[name]=(n,blob)
            other+=1
        need(len(paths)==row['objects'] and all(n>=0 and len(sha)==40 for n,sha in paths.values()))
        vol+=sum(n for n,_ in paths.values())
        if root is not None:
            folder=Path(root)/row['path']
            for k,(n,sha) in paths.items():
                d=(folder/k).read_bytes()
                need(oid(d)==sha and len(d)==n)
            for k,_,_,_,expected,*_ in row['other']:
                need(hashlib.sha256((folder/k).read_bytes()).hexdigest()==expected)
    src=json.loads((BASE/'MAIN.json').read_bytes())
    need(src['checked']+src['folders']==src['paths'] and src['remaining']==[])
    cm=(BASE/'CONTENT_ONLY.tsv').read_text().splitlines()
    need(len(cm)==src['matched']['only_content'] and cm==sorted(cm,key=lambda x:
        (x.split('\t')[0],int(x.split('\t')[1]),x.split('\t')[2].split(','))))
    need(all('hcsn' in x.split('\t')[2].split(',') for x in cm))
    for i in (9,10):
        x=json.loads((BASE.parent/f'MAIN_DELTA_{i}.json').read_bytes())
        need(x['changed_blobs']==len(x['files']) and sorted(x['read'])==sorted(t[0] for t in x['files']))
        if i==10:need(x['base']==prev and x['head']==src['ref'])
        prev=x['head']
    need(text==3903 and other==34 and vol==61245415)
    print(len(b),src['checked'],text,other,vol,'local checkout verification',checkouts[0] is not None)
if __name__=='__main__':main(sys.argv[1:])
