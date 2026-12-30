"""A single fixed public source, gated by an upstream digest and explicit blob references."""
from hashlib import sha1,sha256
from pathlib import Path
from urllib.request import Request,build_opener
from http.client import IncompleteRead
import gzip,json,time
from context_transfer.source import Static
from context_transfer.model import need

HERE=Path(__file__).resolve().parent
ORIGIN='budzianowski/multiwoz'
REV='fe0c8e65cfcd8462bd33c86e35f21addc84ca82b'
BASE='https://raw.githubusercontent.com/'+ORIGIN+'/'+REV+'/'
FOLDER='data/MultiWOZ_2.2/'


def files():
    src=json.loads((HERE/'SOURCE.json').read_bytes())
    need(src['origin']==ORIGIN and src['ref']==REV)
    names=[FOLDER+part+'/dialogues_%03d.json'%i for part in ('test','dev') for i in (1,2)]
    names.append(FOLDER+'schema.json')
    need(sorted(names)==[item[0] for item in src['files']])
    return src['files']


def read(item):
    need(item in files())
    name,n,blob=item
    need(0<n<=12000000)
    for retry in range(4):
        try:
            req=Request(BASE+name,headers={'Accept-Encoding':'gzip'})
            with build_opener(Static).open(req,timeout=75) as resp:
                need(resp.status==200 and resp.geturl()==BASE+name)
                enc=resp.headers.get('Content-Encoding','identity')
                if enc=='gzip':
                    with gzip.GzipFile(fileobj=resp) as plain:
                        raw=plain.read(n+1)
                else:
                    need(enc=='identity')
                    raw=resp.read(n+1)
                if len(raw)!=n:
                    raise OSError('incomplete public shard')
            need(sha1(b'blob %d\0'%n+raw).hexdigest()==blob)
            return sha256(raw).hexdigest(),json.loads(raw)
        except (OSError,IncompleteRead,EOFError):
            if retry==3:
                raise
            time.sleep(1+retry)


def public():
    inventory=files()
    meta=next(z for z in inventory if z[0]==FOLDER+'schema.json')
    digest,body=read(meta)
    schema=next(s for s in body if s['service_name']=='restaurant')
    need({'restaurant-name','restaurant-booktime','restaurant-area'}<={f['name'] for f in schema['slots']})
    intent=next(z for z in schema['intents'] if z['name']=='book_restaurant')
    need(not intent.get('required_slots'))
    yield 'schema',meta[0],digest,()
    for split in ('test','dev'):
        for item in inventory:
            if item[0].startswith(FOLDER+split+'/'):
                h,items=read(item)
                yield split,item[0],h,items
