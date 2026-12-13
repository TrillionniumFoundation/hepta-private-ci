import gzip,csv,sys,struct,base64,zlib,hashlib,shutil
from pathlib import Path
from policy import run
p=Path(__file__).resolve().parent
q=Path(sys.argv[1]) if len(sys.argv)>1 else None
def table(fname):
    with gzip.open(q/fname,'rt')as f:return list(csv.DictReader(f))
with (p/'results.csv').open('w')as f:
    w=csv.writer(f,lineterminator='\n');w.writerow('model seed width divisor swaps improvement_q10000 gain trace'.split())
    for src in ('same','pool'):
        if q:ranks={(x['tag'],x['id']):int(x['score'])for x in table('rank/trace.csv.gz')if x['source']==src}
        for tag in 'IJ':
            name=src+tag;fixture=p/(name+'.bin')
            if q:
                data=[];topics={}
                for x in table('proof/capacity-stream.csv.gz'):
                    if x['tag']!=tag:continue
                    s=round(ranks[tag,x['id']]*10000/(2**38*256))
                    y=int(int(x['gap'])<=52698)
                    assert y==int(int(x['action'])!=0)
                    data.append(struct.pack('<hB b B',s,y,(x['grid']==x['true'])-(x['cheap']==x['true']),topics.setdefault(x['topic'],len(topics))))
                fixture.write_bytes(b''.join(data))
            raw=fixture.read_bytes();z=base64.b64encode(zlib.compress(raw,9)).decode()
            job=(p/'policy.py').read_text()+f"\n\ncloud({name!r},{z!r})\n"
            tmp=p.parent/'cloud';tmp.mkdir(exist_ok=True)
            (tmp/(name+'.py')).write_text(job)
            rows,blob=run(name,raw);w.writerows(rows)
            (p/(name+'.json')).write_bytes(blob)
            print(name,len(job),hashlib.sha256(job.encode()).hexdigest(),hashlib.sha256(blob).hexdigest(),flush=True)
