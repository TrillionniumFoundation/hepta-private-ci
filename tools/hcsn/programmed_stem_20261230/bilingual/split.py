"""Make a local, minimal, deterministic view of two public MASSIVE 1.1 test partitions."""
from pathlib import Path
from hashlib import sha256
import sys,tarfile,json,gzip,io
URL='https://amazon-massive-nlu-dataset.s3.amazonaws.com/amazon-massive-dataset-1.1.tar.gz'
LANG=('en-US','zh-CN')

def pack(b):
    if len(b)!=40251390:
        raise ValueError('check the distribution version')
    info={'url':URL,'size':len(b),'sha256':sha256(b).hexdigest(),'split':'test','source':{}}
    data={}
    with tarfile.open(fileobj=io.BytesIO(b),mode='r:gz') as f:
        for item in f:
            locale=Path(item.name).stem
            if locale not in LANG or not item.isfile() or not item.name.endswith('.jsonl'):
                continue
            if locale in data or item.size>40_000_000:
                raise ValueError('unexpected member')
            raw=f.extractfile(item).read()
            rows=[]
            for line in raw.splitlines():
                x=json.loads(line)
                if x['partition']=='test':
                    if x['locale']!=locale or type(x['utt'])!=str:
                        raise ValueError('unexpected field')
                    rows.append([str(x['id']),x['utt'],x['intent']])
            info['source'][locale]=dict(member=item.name,bytes=len(raw),sha256=sha256(raw).hexdigest(),n=len(rows))
            data[locale]=rows
    if set(data)!=set(LANG):
        raise ValueError('missing test partitions')
    z=json.dumps(data,ensure_ascii=False,separators=(',',':'),sort_keys=True).encode('utf8')
    info['view']=sha256(z).hexdigest()
    return gzip.compress(z,mtime=0),info

if __name__=='__main__':
    z,info=pack(Path(sys.argv[1]).read_bytes())
    with Path(sys.argv[2]).open('xb') as f:
        f.write(z)
    print(json.dumps(info,sort_keys=True,indent=1))
