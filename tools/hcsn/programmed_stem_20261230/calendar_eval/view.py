"""Local derived fields. No raw text or annotations leave the evaluation directory."""
import hashlib,gzip,tarfile,json,sys
from pathlib import Path
ARCHIVE='4cba5faa11c71437928e17cb1b9b3d8b8e727e7ea363a3a9a8045e19c0491577'
LANG=('en-US','zh-CN')
TASKS=('alarm_query','alarm_set','alarm_remove','calendar_query','calendar_set','calendar_remove')

def extract(path):
    if hashlib.sha256(Path(path).read_bytes()).hexdigest()!=ARCHIVE:
        raise ValueError('wrong input')
    rows={}
    with tarfile.open(path,'r:gz') as f:
        for item in f:
            loc=Path(item.name).stem
            if loc not in LANG or not item.name.endswith('.jsonl') or not item.isfile():
                continue
            samples=[]
            for line in f.extractfile(item):
                r=json.loads(line)
                if r['partition']=='test' and r['intent'] in TASKS:
                    samples.append([str(r['id']),r['annot_utt']])
            rows[loc]=samples
    data=json.dumps(rows,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
    return gzip.compress(data,mtime=0),{'source':ARCHIVE,'annotations':hashlib.sha256(data).hexdigest()}

if __name__=='__main__':
    b,info=extract(sys.argv[1])
    with Path(sys.argv[2]).open('xb') as f:
        f.write(b)
    print(json.dumps(info,sort_keys=True,indent=1))
