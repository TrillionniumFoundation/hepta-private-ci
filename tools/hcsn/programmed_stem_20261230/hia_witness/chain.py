"""Pure commitment format. No database, model or mutable process state."""
from hashlib import sha256
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
PRIOR = '9e9275ddb1f066b2f4a87defb6d8fc747a06fa23fdf9691f01b82e8ef9346fef'
SCOPE = 'hepta.hia-witness.v1'


class Refusal(Exception):
    def __init__(self,label):
        super().__init__(label)
        self.code = label


def require(test,label):
    if not test:
        raise Refusal(label)


def pack(x):
    return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),
                      allow_nan=False).encode('utf8')


def sha(raw):
    return sha256(raw).hexdigest()


def digest(x):
    return sha(pack(x))


def hex_value(x,size=64):
    return type(x) is str and bool(re.fullmatch('[0-9a-f]{'+str(size)+'}',x))


def num(x):
    return type(x) is int and x>=0


def make(previous,head,revoked=False):
    record = dict(protocol=SCOPE,head=head,revoked=revoked,
                  index=0 if previous is None else previous['index']+1,
                  predecessor=None if previous is None else digest(previous))
    verify(previous,record)
    return record


def verify(previous,r):
    require(type(r) is dict and set(r)=={'protocol','head','revoked','index','predecessor'}
            and r['protocol']==SCOPE and type(r['revoked']) is bool
            and num(r['index']),'envelope')
    h = r['head']
    require(type(h) is dict and set(h)=={'line','seq','tick','total','input','version','plan',
                                        'previous','object'},'fields')
    require(hex_value(h['line'],32) and all(hex_value(h[k]) for k in
            ('object','input','plan','version')),'digest')
    require(all(num(h[k]) for k in ('seq','tick','total')) and h['total']>0 and
            h['seq']<=h['tick']<=h['total'],'clock')
    if previous is None:
        require(not r['revoked'] and not r['index'] and r['predecessor'] is None and
                h['seq']==h['tick']==0 and h['previous'] is None,'genesis')
        return
    require(not previous['revoked'],'revoked')
    require(r['index']==previous['index']+1 and r['predecessor']==digest(previous),'link')
    a = previous['head']
    for key in ('line','input','version','plan','total'):
        require(h[key]==a[key],'wrong_'+key)
    if r['revoked']:
        require(pack(h)==pack(a),'revocation_target')
    else:
        require(h['seq']==a['seq']+1 and h['tick']>a['tick'] and h['previous']==a['object']
                and h['object']!=a['object'],'nonmonotonic')


def validate(chain):
    require(type(chain) is list and chain,'empty')
    prev = None
    for row in chain:
        verify(prev,row)
        prev = row
    return chain


def tip(chain):
    v = chain[-1]
    return dict(index=v['index'],digest=digest(v))


def compare(a,b):
    validate(a)
    validate(b)
    n = min(len(a),len(b))
    require(pack(a[:n])==pack(b[:n]),'fork')
    return len(a)-len(b)
