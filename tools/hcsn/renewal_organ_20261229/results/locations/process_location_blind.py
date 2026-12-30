"""English blind I/O only. Input fields must be participants and sentence_texts.
Do not pass any labels. Each JSONL output row holds plain candidates before state.
"""
from pathlib import Path
import json,os,hashlib,sys,argparse
from process_locations import LocationField
from process_location_patch import patch
def blob(x):return (json.dumps(x,ensure_ascii=False,separators=(',',':'))+'\n').encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def forward(row,k=5):
    if type(row)is not dict or set(row)!={'participants','sentence_texts'}:raise ValueError('visible fields')
    if not all(type(v)is list and v and all(type(x)is str and x.strip()for x in v)for v in row.values()):
        raise ValueError('strings')
    if type(k)is not int or k not in (1,3,5,10):raise ValueError('budget')
    f=LocationField(row);instant=f.predict('instant');state=f.predict()
    edit,_=patch(f,instant)
    output=[]
    for j in range(f.P):
        slots=[]
        for t in range(1,f.T+1):
            x=f.ranked(j,t,'prefix')
            slots.append(dict(count=len(x),ordered=sha(blob(x)),top=[v._asdict()for v in x[:k]]))
        output.append(slots)
    return dict(candidates=output,state=state,instant=instant,instant_eligible=edit)
def run(src,pin,target,k):
    os.umask(0o077)
    if target.exists():raise ValueError('existing destination')
    b=src.read_bytes()
    if sha(b)!=pin:raise ValueError('input identity')
    packets=[forward(json.loads(x),k)for x in b.splitlines()]
    if not packets:raise ValueError('empty input')
    data=b''.join(blob(e)for e in packets)
    sources={n:sha(Path(__file__).with_name(n).read_bytes())for n in
             ('process_locations.py','process_location_patch.py','process_location_blind.py')}
    stamp=dict(input=pin,sources=sources,k=k,rows=len(packets),output=sha(data))
    target.mkdir(mode=0o700)
    with (target/'predictions.jsonl').open('xb') as f:f.write(data)
    with (target/'seal.json').open('xb') as f:f.write(blob(stamp))
    return stamp
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('src',type=Path);ap.add_argument('pin');ap.add_argument('target',type=Path)
    ap.add_argument('--k',default=5,type=int)
    print(json.dumps(run(**vars(ap.parse_args())),sort_keys=True))
