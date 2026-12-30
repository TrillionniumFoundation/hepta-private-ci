"""Owner-side train projection. No test, dev, questions, answers or KB in reports.
All code restricted to six immutable public training files."""
from pathlib import Path
from hashlib import sha256
import sys,os,json,collections,tempfile
ROOT=Path(__file__).resolve().parent
PIN='73ebf46e2b12040cb351f90f834f80e4c53f48eb60040d7e5c40d1255008fc46'
COUNT=(96106,118980,114196)
def need(x):
    if not x:raise ValueError('training projection contract')
def digest(data):return sha256(data).hexdigest()
def questions(source,pins,h,name):
    need(name in ('vanilla','ntm')and h in (1,2,3))
    key=f'{h}-hop/{name}/qa_train.txt';p=source/key
    need(p.is_file()and not p.is_symlink())
    n,pin=pins[key]
    # Authenticate immutable file bytes separately. During projection, drop
    # the suffix before decoding any text. No paired label comparison.
    chk=sha256()
    with p.open('rb')as raw:
        for b in iter(lambda:raw.read(65536),b''):chk.update(b)
        need(raw.tell()==n and chk.hexdigest()==pin)
        raw.seek(0)
        for line in raw:
            k=line.find(b'\t')
            need(k>0)
            yield line[:k]
def mask(raw):
    if raw.count(b'[')!=1 or raw.count(b']')!=1:return None
    l,sep,r=raw.partition(b'[');name,close,t=r.partition(b']')
    if not close or not name.strip():return None
    templ=l+b'[]'+t
    need(not any(x in templ for x in (b'\r',b'\n',b'\t')))
    return name,templ.decode('utf8')
def main(source,seed_file,path):
    plan=(ROOT/'plan.json').read_bytes()
    need(digest(plan)==PIN)
    cfg=json.loads(plan)
    trusted=(ROOT/'training_only_pins.json').read_bytes()
    need(digest(trusted)==cfg['source_sha256'])
    pins=json.loads(trusted);need(len(pins)==6)
    seed=seed_file.read_bytes()
    need(len(seed)==32 and digest(b'MetaQA-template-pair-1\0'+seed)==cfg['order_commitment'])
    counts=collections.Counter();pairs=[];choices=set()
    for h,n in enumerate(COUNT,1):
        a=questions(source,pins,h,'vanilla');b=questions(source,pins,h,'ntm')
        seen=0
        for i,(x,y)in enumerate(zip(a,b,strict=True)):
            seen+=1
            left=mask(x);right=mask(y)
            if left is None or right is None:
                counts['malformed']+=1;continue
            if left[0]!=right[0]:
                counts['topic_mismatch']+=1;continue
            topic_a,left=left;topic_b,right=right
            line=(json.dumps([left,right],ensure_ascii=False,separators=(',',':'))+'\n').encode()
            rank=sha256(b'MetaQA-template-shuffle-v1\0'+seed+f'{h}:{i}'.encode()).digest()
            choices.add(line);pairs.append((rank,line))
        need(seen==n)
    pairs.sort(key=lambda x:x[0])
    need(len(pairs)+counts['malformed']+counts['topic_mismatch']==sum(COUNT))
    h=sha256()
    with path.open('xb')as out:
        for i,(rank,line)in enumerate(pairs):
            if i:need(rank!=pairs[i-1][0])
            out.write(line);h.update(line)
        out.flush();os.fsync(out.fileno())
    need(digest(path.read_bytes())==h.hexdigest())
    return dict(plan_sha256=PIN,seed_commitment=cfg['order_commitment'],
        training_input_pairs=sum(COUNT),accepted=len(pairs),malformed=counts['malformed'],
        subject_mismatch=counts['topic_mismatch'],distinct_template_pairs=len(choices),
        retained_extra_occurrences=len(pairs)-len(choices),bytes=path.stat().st_size,
        program=digest(Path(__file__).read_bytes()),projection_sha256=h.hexdigest())
if __name__=='__main__':
    os.umask(0o077)
    need(len(sys.argv)==4)
    print(json.dumps(main(*map(Path,sys.argv[1:])),sort_keys=True))
