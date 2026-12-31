"""Extract the frozen archive and role tables from the 1B physical response."""
from hashlib import sha256
import json
from pathlib import Path
from types import MappingProxyType
import zlib
import numpy as np

HERE = Path(__file__).resolve().parent
STEM = HERE.parent
SHAPE = (38,2560,28)
PREFIX = 61440*28
CATALOG = 'a6967b8bb92b577c666e0209ecab5b25a1c6a6568ce51df43817dcd71bd74555'
VOCAB = '9fcc6501e6688a7ecce64d42ddacea155286879405ed377fa180c61e19a068dc'
LEVEL = (0,2,3,4,5,6,7,8,9,10,12,13,15,16)
BASE = {'bilingual/WEIGHTS.json':'7a5d7ff05a61651a626dde4a2ba3589ddb9e90cf43972a922dd6edacb6b94d99',
        'intent/WEIGHTS.json':'0f74b312abc037021a09467631b76da092ae8a18e849d666534cb23a9910a1a1'}
ORDER = ('lease','bilingual_slots/WEIGHTS.json','action_field/WEIGHTS.json',
         'table_cell/WEIGHTS.json','table_where/WEIGHTS.json','composition/WEIGHTS.json',
         'context_edit/WEIGHTS.json','voice_output/WEIGHTS.json','modal_voice/HEAD.json',
         'modal_spelling/HEAD.json','modal_words/HEAD.json')


def sha(b):
    return sha256(b).hexdigest()


def check(b):
    if not b:
        raise ValueError('incompatible numerical archive')


def catalog():
    raw = (STEM/'joint_scale/FIELDS.json').read_bytes()
    check(sha(raw)==CATALOG)
    return json.loads(raw)['10']


def logical(t):
    check(t.dtype==np.uint8 and t.shape==SHAPE and t.max()<=1)
    # Inverse of the non-contiguous address layout. No compiler imports.
    return np.concatenate([a.ravel() for a in (
        t[:24,:1024],t[:24,1024:2048],t[24:30,:2048],t[:30,2048:],t[30:])])


def expand(packed,meta):
    check(tuple(sorted(meta,key=lambda k:meta[k]['offset']))==ORDER)
    out,start = {},0
    for name in ORDER:
        item = meta[name]
        check(item['offset']==start)
        end = start+item['compressed']
        check(start<end<=len(packed) and 0<item['bytes']<=160000)
        obj = zlib.decompressobj()
        try:
            raw = obj.decompress(packed[start:end], item['bytes']+1)
        except zlib.error:
            raise ValueError('damaged compressed record') from None
        check(obj.eof and not obj.unused_data and not obj.unconsumed_tail)
        check(len(raw)==item['bytes'] and sha(raw)==item['raw'])
        out[name] = raw
        start = end
    check(start==len(packed))
    return out


def roles(t):
    raw = (STEM/'confluence/VOCAB.json').read_bytes()
    check(sha(raw)==VOCAB)
    d = json.loads(raw)
    def decode(a):
        ids = a.reshape(-1,7,4).astype('i8') @ (1 << np.arange(4))
        check(ids.max()<len(LEVEL))
        return np.asarray(LEVEL)[ids].tolist()
    bi = d['bi']
    bi['lex'] = {'en':{},'zh':{}}
    for (lang,word),row in zip(d['words'],decode(t[21,:650]),strict=True):
        bi['lex'][lang][word] = row
    tt = d['temporal']
    tt['lexicon'] = dict(zip(d['phrases'],decode(t[22,:423]),strict=True))
    out = {}
    for name,m in zip(BASE,(bi,tt),strict=True):
        b=(json.dumps(m,sort_keys=True,separators=(',',':'),ensure_ascii=False)+'\n').encode()
        check(sha(b)==BASE[name])
        out[name]=b
    return out


class Archive:
    def __init__(self,raw):
        m=catalog()
        check(type(raw) is bytes and len(raw)==int(np.prod(SHAPE)) and sha(raw)==m['image'])
        t=np.frombuffer(raw,'u1').reshape(SHAPE)
        b=logical(t)
        check(sha(b.tobytes())==m['logical'] and sha(b[:PREFIX].tobytes())==m['shared'])
        check(sha(t[:24,:1024].tobytes())==m['old'])
        begin=24*1024*28+sum(k['bits'] for k in m['parts'])
        check(not b[begin:PREFIX].any())
        n=sum(v['compressed'] for v in m['archive'].values())
        check(not b[PREFIX+8*n:].any())
        packed=np.packbits(b[PREFIX:PREFIX+8*n],bitorder='little').tobytes()
        self.parts=MappingProxyType(expand(packed,m['archive']))
        self.lexical=MappingProxyType(roles(t))
        self.image=m['image']
        self.packed=sha(packed)
        self.shared=m['shared']

    @classmethod
    def load(cls,path):
        return cls(Path(path).read_bytes())
