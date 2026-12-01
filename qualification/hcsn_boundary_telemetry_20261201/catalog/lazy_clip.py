"""Read original uncompressed TorchScript storages lazily and evaluate CLIP in FP32."""
import collections
from dataclasses import dataclass
import io
import pickle
import struct
import zipfile
import numpy as np
from scipy.special import expit,softmax


class Arch:
    pass


@dataclass
class Ref:
    key:str
    dtype:str
    start:int
    shape:tuple
    stride:tuple


def rebuild(store,offset,shape,stride,requires_grad,hooks):
    _,dtype,key,_,_=store
    return Ref(key,dtype,offset,shape,stride)


class Header(pickle.Unpickler):
    def find_class(self,module,name):
        if module.startswith('__torch__.'):return Arch
        if module=='collections' and name=='OrderedDict':return collections.OrderedDict
        if module=='torch._utils' and name=='_rebuild_tensor_v2':return rebuild
        if module=='torch' and name in ('FloatStorage','HalfStorage','LongStorage'):
            return {'FloatStorage':'<f4','HalfStorage':'<f2','LongStorage':'<i8'}[name]
        raise ValueError((module,name))
    def persistent_load(self,token):
        assert token[0]=='storage'
        return token


class Weights:
    def __init__(self,path):
        self.path=path;self.refs={};self.offset={}
        with zipfile.ZipFile(path) as z,open(path,'rb') as fp:
            item=Header(io.BytesIO(z.read('ViT-B-32/data.pkl'))).load()
            self.walk('',item)
            for ref in self.refs.values():
                name='ViT-B-32/data/'+ref.key
                info=z.getinfo(name)
                assert info.compress_type==zipfile.ZIP_STORED
                fp.seek(info.header_offset)
                local=fp.read(30)
                assert local[:4]==b'PK\x03\x04'
                l,e=struct.unpack_from('<HH',local,26)
                self.offset[ref.key]=info.header_offset+30+l+e
        assert len(self.refs)>=300
    def walk(self,prefix,obj):
        if isinstance(obj,Ref):
            self.refs[prefix]=obj
        elif isinstance(obj,Arch):
            for k,v in vars(obj).items():self.walk(prefix+'.'+k if prefix else k,v)
    def raw(self,name):
        r=self.refs[name]
        dtype=np.dtype(r.dtype)
        nt=int(np.prod(r.shape)) if r.shape else 1
        flat=np.memmap(self.path,dtype=dtype,mode='r',offset=self.offset[r.key]+r.start*dtype.itemsize,shape=(nt,))
        view=np.lib.stride_tricks.as_strided(flat,shape=r.shape,strides=tuple(i*dtype.itemsize for i in r.stride))
        return view
    def get(self,name):
        return np.array(self.raw(name),dtype=np.float32,copy=True)


class Encoder:
    def __init__(self,path):
        self.weights=Weights(path)
    def layernorm(self,x,key):
        w=self.weights
        diff=x-x.mean(-1,keepdims=True)
        return diff/np.sqrt((diff*diff).mean(-1,keepdims=True)+np.float32(1e-5))*w.get(key+'.weight')+w.get(key+'.bias')
    def affine(self,x,key):
        w=self.weights
        return (x@w.get(key+'.weight').T)+w.get(key+'.bias')
    def block(self,x,key,nheads,causal):
        y=self.layernorm(x,key+'.ln_1')
        key1=key+'.attn'
        qkv=y@self.weights.get(key1+'.in_proj_weight').T+self.weights.get(key1+'.in_proj_bias')
        n,l,d=y.shape
        q,k,v=qkv.reshape(n,l,3,nheads,d//nheads).transpose(2,0,3,1,4)
        scores=(q@k.swapaxes(-1,-2))*np.float32((d//nheads)**-.5)
        if causal:scores+=np.triu(np.full((l,l),-np.inf,dtype=np.float32),1)
        value=(softmax(scores,axis=-1)@v).transpose(0,2,1,3).reshape(n,l,d)
        x=x+self.affine(value,key1+'.out_proj')
        z=self.affine(self.layernorm(x,key+'.ln_2'),key+'.mlp.c_fc')
        z=z*expit(np.float32(1.702)*z)
        return x+self.affine(z,key+'.mlp.c_proj')
    def image(self,pixels):
        w=self.weights
        n=len(pixels)
        # Original convolution has stride=kernel=32 and no padding or bias.
        patches=pixels.reshape(n,3,7,32,7,32).transpose(0,2,4,1,3,5).reshape(n,49,-1)
        x=patches@w.get('visual.conv1.weight').reshape(768,-1).T
        x=np.concatenate((np.broadcast_to(w.get('visual.class_embedding'),(n,1,768)),x),axis=1)
        x=self.layernorm(x+w.get('visual.positional_embedding'),'visual.ln_pre')
        for i in range(12):x=self.block(x,'visual.transformer.resblocks.'+str(i),12,False)
        return self.layernorm(x[:,0],'visual.ln_post')@w.get('visual.proj')
    def text(self,tokens):
        w=self.weights
        # Causal attention makes later padding irrelevant for the end-token embedding.
        idx=tokens.argmax(1);cutoff=int(idx.max())+1
        tokens=tokens[:,:cutoff]
        x=np.array(w.raw('token_embedding.weight')[tokens],dtype=np.float32)+w.get('positional_embedding')[:cutoff]
        for i in range(12):x=self.block(x,'transformer.resblocks.'+str(i),8,True)
        return self.layernorm(x[np.arange(len(tokens)),idx],'ln_final')@w.get('text_projection')
