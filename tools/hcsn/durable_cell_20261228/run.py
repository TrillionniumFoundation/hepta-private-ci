"""A trusted, local historical driver. Child requests contain no future results."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from time import monotonic
from ..online_cell_20261228.replay import SIZES
from .store import check


def call(**body):
    out = subprocess.run([sys.executable,'-B','-m',__package__+'.worker'],
        input=json.dumps(body,allow_nan=False),text=True,stdout=subprocess.PIPE,check=True)
    pin = out.stdout.strip()
    check(len(pin)==64 and len(bytes.fromhex(pin))==32,'invalid response')
    return pin


def run(models,drives,ledger,panel,out,size):
    start = monotonic()
    root = out/size
    root.mkdir(parents=True,exist_ok=False)
    p = json.loads(panel.read_bytes())
    sources = [(s['repo'],s['workflow']) for s in p]
    check(len(set(sources))==len(sources) and all(48<=len(s['y'])<=128 for s in p),'panel')
    source = sha256(json.dumps(sources).encode()).hexdigest()
    entry = next(x for x in map(json.loads,ledger.read_text().splitlines()) if x['size']==size)
    common = dict(root=str(root),source=source)
    observer = dict(mode='advance',models=str(models),drives=str(drives),
                    parent=entry['parent'],drive=entry['manifest'],size=size,**common)
    pin,receipt = '',''
    history = []
    seen = 0
    for i in range(9):
        until = min(8+16*i,128)
        block = [s['y'][seen:until] for s in p]
        more = [len(s['y'])>until for s in p]
        pin = call(index=i,pin=pin,receipt=receipt,block=block,more=more,**observer)
        seen = until
        item = dict(version=pin,until=until,active=sum(more))
        if any(more):
            receipt = call(mode='consume',index=i,pin=pin,**common)
            item['use'] = receipt
        history.append(item)
        with (root/'driver.jsonl').open('a') as f:
            print(json.dumps(item),file=f)
        print(size,i,until,pin[:12],round(monotonic()-start,3),flush=True)
        if not any(more):
            break
    record = dict(size=size,parent=entry['parent'],drive=entry['manifest'],source=source,
                  panel=sha256(panel.read_bytes()).hexdigest(),seconds=monotonic()-start,
                  timeline=history)
    (root/'run.json').write_text(json.dumps(record,indent=2)+'\n')


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    for k in ('models','drives','ledger','panel','out'):
        parser.add_argument(k,type=Path)
    parser.add_argument('sizes',choices=SIZES,nargs='+')
    a = parser.parse_args()
    for size in a.sizes:
        run(a.models,a.drives,a.ledger,a.panel,a.out,size)
