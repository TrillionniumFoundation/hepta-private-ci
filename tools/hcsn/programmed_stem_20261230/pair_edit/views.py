"""Separate bare paired inputs from the held-out locale and all grading labels."""
from pathlib import Path
from hashlib import sha256
import sys,tarfile,json,gzip,io
URL='https://amazon-massive-nlu-dataset.s3.amazonaws.com/amazon-massive-dataset-1.1.tar.gz'
ORIGINAL='4cba5faa11c71437928e17cb1b9b3d8b8e727e7ea363a3a9a8045e19c0491577'
LANG={'en-US':'dev','zh-CN':'dev','zh-TW':'test'}

def collect(b):
    if sha256(b).hexdigest()!=ORIGINAL:
        raise ValueError('wrong MASSIVE archive')
    files={}
    by={}
    with tarfile.open(fileobj=io.BytesIO(b),mode='r:gz') as f:
        for item in f:
            loc=Path(item.name).stem
            if loc not in LANG or not item.isfile() or not item.name.endswith('.jsonl'):
                continue
            if loc in by or item.size>40_000_000:
                raise ValueError('unexpected member')
            raw=f.extractfile(item).read()
            files[loc]=dict(member=item.name,sha256=sha256(raw).hexdigest())
            rows={}
            for line in raw.splitlines():
                r=json.loads(line)
                if r['partition']!=LANG[loc]:
                    continue
                key=str(r['id'])
                if key in rows or r['locale']!=loc:
                    raise ValueError('unexpected row')
                rows[key]=(r['utt'],r['intent'])
            by[loc]=rows
    en,zh,final=(by[k] for k in LANG)
    if set(en)!=set(zh) or set(en)&set(final) or any(en[k][1]!=zh[k][1] for k in en):
        raise ValueError('inconsistent pairs')
    pairs=[[i,en[i][0],zh[i][0]] for i in sorted(en)]
    grade=dict(dev=[[i,en[i][1]] for i in sorted(en)],
         held=[[i,*final[i]] for i in sorted(final)])
    return files,{'inputs':pairs,'grading':grade}

def prepare(b):
    files,views=collect(b)
    out={}
    info={'url':URL,'archive':ORIGINAL,'members':files,'views':{}}
    for k,v in views.items():
        z=json.dumps(v,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode('utf8')
        info['views'][k]=sha256(z).hexdigest()
        out[k]=gzip.compress(z,mtime=0)
    return out,info


if __name__=='__main__':
    out,info=prepare(Path(sys.argv[1]).read_bytes())
    for k,z in out.items():
        with (Path(sys.argv[2])/(k+'.gz')).open('xb') as f:
            f.write(z)
    print(json.dumps(info,sort_keys=True,indent=1))
