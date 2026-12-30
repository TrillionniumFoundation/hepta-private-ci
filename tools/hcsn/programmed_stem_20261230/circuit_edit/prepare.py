"""Local preparation from the pinned public release. Text only for training."""
from pathlib import Path
from hashlib import sha1,sha256
import argparse,json,re

REPO='UniversalDependencies/UD_English-Atis'
REV='d0fb65679ba4ee753d47a0a3ee37d8b100359387'
BLOBS={'train':'e9fe577d1728d0b6fe95a1de62f80d5b4bd2df0f',
       'dev':'2318e366c641dd2ee795e6d0b9a8adff5a289015',
       'test':'e62a887504377d7817854eff82e28ddaf4bc86bf'}
TEXT='f3dc3b18a3e366ec51d30a284c465b1f2ef8ad4c77750cd15dddc9e55718c07b'
def sha(b):return sha256(b).hexdigest()
def pack(x):return json.dumps(x,separators=(',',':'),ensure_ascii=False).encode('utf-8')
def read(src,split):
    buf=(src/f'en_atis-ud-{split}.conllu').read_bytes()
    assert sha1(b'blob '+str(len(buf)).encode()+b'\0'+buf).hexdigest()==BLOBS[split]
    rows=[]
    for s in re.split(r'\n\n+',buf.decode('utf-8').strip()):
        words=[]
        for line in s.split('\n'):
            if not re.match(r'^\d+\t',line):continue
            v=line.split('\t')
            words.append(v[1] if split=='train' else [v[1],v[3],int(v[6]),v[7]])
        rows.append(words)
    out=pack(rows)
    if split=='train':assert sha(out)==TEXT
    return out
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('source',type=Path)
    p.add_argument('destination',type=Path)
    args=p.parse_args()
    args.destination.mkdir(exist_ok=True)
    for split in BLOBS:
        with (args.destination/(split+'.json')).open('xb') as f:f.write(read(args.source,split))
