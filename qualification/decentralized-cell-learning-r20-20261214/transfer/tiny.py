"""Pinned, NumPy-only GPT-2 inference. Reads float32 safetensors, computes in float64."""
from pathlib import Path
import json, hashlib, struct
import numpy as np

D=Path(__file__).resolve().parent
PIN='116d2ca2800c1792d8ee7a211c94b1dd1f66f553'
PREFIX='qualification/public-historical-a-qwen2-052-20261123/run'
IDS=np.arange(243,257)
def sha(b):
    return hashlib.sha256(b).hexdigest()

def legacy(prompt):
    return '### User\n'+prompt+'\n### Assistant\n'

def new_input(x):
    return 'Task:'+''.join(str(int(v)) for v in x)+'?'

class Tiny:
    def __init__(self,root,arm,edited=None):
        root=Path(root)
        self.arm=arm
        hashes={key:h for h,key in (line.split() for line in (D/'checkpoints.sha256').read_text().splitlines())}
        def read(name):
            k=arm+'-checkpoint/'+name
            b=(root/k).read_bytes()
            if sha(b)!=hashes[k]:raise ValueError(k)
            return b
        cfg=json.loads(read('config.json'))
        assert cfg['model_type']=='gpt2' and cfg['activation_function']=='gelu_new'
        assert (cfg['n_embd'],cfg['n_layer'],cfg['n_head'],cfg['vocab_size'])==(32,2,4,259)
        self.eps=cfg['layer_norm_epsilon']
        t=json.loads(read('tokenizer.json'))['model']
        assert t['merges']==[]
        self.vocab=t['vocab']
        self.raw=read('model.safetensors')
        self.offset=8+struct.unpack('<Q',self.raw[:8])[0]
        self.table=json.loads(self.raw[8:self.offset])
        if edited is not None:
            assert edited[:self.offset]==self.raw[:self.offset] and len(edited)==len(self.raw)
            self.raw=edited
        self.w={}
        for k,v in self.table.items():
            if k=='__metadata__':continue
            assert v['dtype']=='F32'
            p,q=v['data_offsets']
            self.w[k[12:]]=np.frombuffer(self.raw[self.offset+p:self.offset+q],'<f4').reshape(v['shape']).astype(float)
        assert self.w['wte.weight'].shape==(259,32)
        self.embedding=self.w['wte.weight']
    def patch(self,new):
        assert new.shape==(14,32) and np.isfinite(new).all()
        w=self.embedding.copy()
        w[IDS]=new.astype('<f4')
        pos=self.table['transformer.wte.weight']['data_offsets'][0]+self.offset
        return self.raw[:pos]+w.astype('<f4').tobytes()+self.raw[pos+4*w.size:]
    def ids(self,s):
        return [self.vocab[{'\n':'Ċ',' ':'Ġ'}.get(c,c)]for c in s]
    def features(self,tokens):
        w=self.w
        tokens=np.asarray(tokens,dtype=np.int64)
        batch,n=tokens.shape
        assert n<=250
        h=self.embedding[tokens]+w['wpe.weight'][:n]
        future=np.triu(np.ones((n,n),bool),1)
        def norm(h,prefix):
            m=h.mean(-1,keepdims=True)
            return (h-m)/np.sqrt(((h-m)**2).mean(-1,keepdims=True)+self.eps)*w[prefix+'.weight']+w[prefix+'.bias']
        def dense(h,prefix):
            return h@w[prefix+'.weight']+w[prefix+'.bias']
        for idx in range(2):
            pre=f'h.{idx}.'
            qkv=dense(norm(h,pre+'ln_1'),pre+'attn.c_attn')
            q,k,v=[part.reshape(batch,n,4,8).transpose(0,2,1,3) for part in np.split(qkv,3,axis=-1)]
            att=q@k.swapaxes(-2,-1)/np.sqrt(8)
            att[:,:,future]=-np.inf
            p=np.exp(att-att.max(-1,keepdims=True))
            ctx=((p/p.sum(-1,keepdims=True))@v).transpose(0,2,1,3).reshape(batch,n,32)
            h=h+dense(ctx,pre+'attn.c_proj')
            u=dense(norm(h,pre+'ln_2'),pre+'mlp.c_fc')
            v=.5*u*(1+np.tanh(np.sqrt(2/np.pi)*(u+.044715*u**3)))
            h=h+dense(v,pre+'mlp.c_proj')
        return norm(h[:,-1], 'ln_f')
    def encode(self,x):
        tokens=np.array([self.ids(new_input(z)) for z in x])
        assert not np.isin(tokens,IDS).any()
        return np.vstack([self.features(tokens[i:i+48]) for i in range(0,len(tokens),48)])
    def old(self):
        prompts=[legacy(p) for p in ('Give the digit zero.','Return the digit zero.')]
        assert sha(prompts[1].encode())=='b3fd2aae2bad88df2a901f9268b6ee643d30a26fb586dafbd1f19e83acb8f30b'
        return np.concatenate([self.features([self.ids(p+s)]) for p in prompts for s in ('','0')])
    def check(self):
        pre=self.old()
        assert (pre@self.embedding.T).argmax(1).tolist()==[18,1,18,1]
        return int(sum(v.size for v in self.w.values()))
