"""Compact role-mask consumer. No reference or generator access. Inputs are visible words only."""
from pathlib import Path
from collections import Counter
import hashlib,json,sys,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import pizza_machine as m
import pizza_scope as s
import pizza_autolex as a
from pizza_autopost import Compiled,FIT
from pizza_autorun import read,write,pack,sha,unpack,verify
SEAL='cac7180c0c7208e47cb4b1455b3bd9a9d7ea323e1cb0e4be83dcad0f1acd2dc5'
POST='fcec04cb04279ab67c2892543dd7b9a0c574bb1c8543c8cd8f6244617223bbc5'

class Port:
    def __init__(self,leaf,words,weights,masks):
        self.lex=leaf
        self.ids={w:i for i,w in enumerate(words)}
        if len(self.ids)!=len(words)or any(not w or (w,)in leaf for w in words):raise ValueError('protected or duplicate address')
        self.rows=np.frombuffer(weights,dtype='<f4').reshape(len(words),4)
        if np.any(np.abs(self.rows)!=1)or any(s.route(k)not in a.ROLES for k in self.rows):raise ValueError('four signed columns')
        coarse,narrow=json.loads(masks)
        self.selector=Compiled({})
        self.selector.coarse={tuple(key):tuple(z)for key,z in coarse}
        self.selector.narrow={tuple(key):z for key,z in narrow}
    @classmethod
    def build(cls,patch):
        table=sorted(patch.edits)
        buf=np.asarray([a.bits(patch.edits[w])for w in table],dtype='<f4').tobytes()
        ctxt=Compiled(patch.anchors).blob()
        return cls(patch.lex,table,buf,ctxt)
    def encode(self,text):
        raw=m.lex(text,self.lex)
        if raw is None:return None
        events=[]
        for i,token in enumerate(raw):
            code,payload=token
            addr=self.ids.get(a.candidate(token,self.lex))
            if addr is not None:
                role=s.route(self.rows[addr])
                if role==self.selector.vote(a.features(raw,i)):code=role
            events.append((code,payload))
        return events
    def predict(self,texts,read=None):
        if read is None:
            table=s.weights()
            read=lambda ids:table[ids]
        return s.streams([self.encode(v)for v in texts],read)

def main(d):
    pins=verify(d)
    x=read(d/'blind/query.json',pins['query'])+read(d/'blind/protected.json',pins['protected'])
    manifest=read(d/'pizza_autoseal.json',SEAL)
    fit=unpack(d,FIT)
    stronger=read(d/'pizza_autopost.json',POST)
    info={}
    protected={a.candidate(token,fit['base'].lex)for t in x[pins['m']:]for token in m.lex(t,fit['base'].lex)}
    for k in ('guard','majority_guard','lexvote_guard'):
        if k=='guard':
            p=fit[k];receipt=manifest
        else:
            source=fit[k.split('_')[0]]
            p=a.Patch(source.lex,source.anchors,{w:t for w,t in source.edits.items()if w not in protected},{})
            receipt=stronger
        port=Port.build(p)
        rows=[port.encode(t)for t in x]
        payload=[[[[z,' '.join(words)] for z,words in row]for row in rows],port.predict(x)]
        if sha(pack(payload))!=receipt['outputs'][k]:raise ValueError('changed role or output')
        text=pack(list(port.ids));b=port.rows.tobytes();ctxt=port.selector.blob()
        info[k]=dict(n=len(x),rows=len(port.ids),addressbytes=len(text),bytes=len(b),contextbytes=len(ctxt),
                     checksum=sha(text+b+ctxt),f32=sha(b),differences=0)
    return dict(program=sha(Path(__file__).read_bytes()),scope=manifest['port'],arms=info)
if __name__=='__main__':
    d=Path(sys.argv[1]);result=main(d);file=d/'pizza_autoport.json'
    if '--check'in sys.argv:
        if file.read_bytes()!=pack(result):raise ValueError('drift')
    else:print(write(file,result))
