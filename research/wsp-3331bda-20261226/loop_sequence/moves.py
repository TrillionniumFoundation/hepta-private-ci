"""Uniform attention over immutable token messages; constant recurrent storage."""
import ast
import ctypes as ct
import subprocess
import tempfile
from contextlib import contextmanager
from snapshot import HERE, VERIFIED, sources, up, arrays, json, sha256, np


@contextmanager
def kernel():
    with tempfile.TemporaryDirectory(dir=HERE,prefix='build-') as tmp:
        lib=tmp+'/stream.so'
        subprocess.run(['g++','-std=c++17','-O3','-shared','-fPIC','-ffp-contract=off',
                       str(HERE/'stream.cpp'),'-o',lib],check=True)
        f=ct.CDLL(lib).forward
        f.argtypes=[np.ctypeslib.ndpointer(dtype=np.int32,flags='C_CONTIGUOUS')]*9
        f.restype=None
        yield f


def integer(x):
    a=np.ascontiguousarray(x,dtype='i4')
    assert np.array_equal(a,x)
    return a


def pack(w):
    r,c=np.where(w)
    return integer(np.column_stack([r,c,w[r,c]]))


class Stream:
    def __init__(self,task,func):
        self.net=up.load(task)
        self.task=task
        self.run=func
        cfg=self.net['cfg']
        self.io=cfg['io']
        self.end=cfg['end_id']
        self.vocab=[ast.literal_eval(word) for word in self.io['vocab'][:self.end]]
        self.rounds=up.loops(cfg['loops'],2,2)
        assert len(cfg['layers'])==1 and cfg['mask']=='causal' and not cfg['position_field']
        data=arrays(task)
        E,V,O=(data[k] for k in ('emb.tok','L0.Wv','L0.Wo'))
        A,B=data['L0.W1'],data['L0.W2']
        assert not np.any(data['L0.Wq']) and not np.any(data['L0.Wk'])
        # All coordinates used by V survive both sublayers without change.
        assert not np.any(O@V) and not np.any(B@V) and not np.any(data['L0.b2'])
        assert not np.any(O[:,np.any(V,1)]) and not np.any(B[:,np.any(V,1)])
        self.embed=integer(E)
        self.signals=integer(E@V)
        self.signal=V.shape[1]
        self.inject=int(np.nonzero(O)[1].min())
        assert np.array_equal(O[:,self.inject:self.inject+self.signal],np.eye(self.signal))
        assert np.count_nonzero(O)==self.signal
        self.out=cfg['d_model']-(self.end+1)
        out=data['out.W']
        assert np.array_equal(out[self.out:,:self.end+1],np.eye(self.end+1))
        assert np.count_nonzero(out)==self.end+1
        assert np.all(data['out.b'][:self.end+1]==0) and np.all(data['out.b'][self.end+1:]==-1)
        self.B=pack(B)
        self.bias=integer(data['L0.b1'])
        self.A=pack(A)
        self.big=int(np.max(abs(A)))
        assert self.big==4*cfg['max_tokens']
        large=np.any(abs(A)>2,axis=0)
        assert large.sum()==3*(self.signal-1)
        for j in np.flatnonzero(large)[::2]:
            assert np.array_equal(A[:,j],A[:,j+1])
            assert np.array_equal(B[j],-B[j+1])
            assert np.all(self.bias[j:j+2]==[0,-1])
        # Compact weights operate on prefix sums rather than means.
        C=A.copy()
        C[:,large] *= 4/self.big
        self.small=pack(C)
        self.deleted=pack(C)
        self.deleted[(self.deleted[:,0]==self.inject)&(self.deleted[:,1]==0),2]=0
        assert np.count_nonzero(self.deleted[:,2]==0)==1

    def generate(self,n,mode):
        prompt=integer([x[0] for x in up.prompt(self.task,self.io,str(n))])
        expected=2**n-1 if self.task=='hanoi' else n*n+2*n
        assert len(prompt)+expected<=self.net['cfg']['max_tokens']
        alg=mode in ('compact','deleted','compact_bf16','suppress_eos')
        a=self.deleted if mode=='deleted' else self.small if alg or mode=='small_mean' else self.A
        rounds={'one':1,'short':self.rounds-1}.get(mode,self.rounds)
        divide=not alg and mode!='big_sum'
        quant=mode in ('bf16','compact_bf16')
        exact=alg and not quant
        config=integer([self.embed.shape[1],len(self.bias),self.signal,self.inject,
                        self.end+1,self.end,rounds,self.out,len(prompt),expected+1,
                        len(a),len(self.B),int(divide),int(quant),int(mode=='suppress_eos'),int(exact)])
        words=np.empty(expected+1,dtype='i4')
        stats=np.zeros(2,dtype='i4')
        self.run(config,prompt,self.embed,self.signals,a,self.bias,self.B,words,stats)
        return words[:stats[0]],int(stats[1])


def hanoi_check(n,seq,vocab):
    expected=2**n-1
    if len(seq)!=expected:
        return False
    lookup=np.zeros((n+1,3,3),dtype=int)
    for token,(disk,a,b) in enumerate(vocab):
        if disk<=n:
            lookup[disk,a,b]=token
    for start in range(1,expected+1,16384):
        t=np.arange(start,min(start+16384,expected+1),dtype=np.int64)
        disk=np.frexp(t & -t)[1]
        direction=np.where((n-disk)%2==0,-1,1)
        peg=(direction*(t>>disk))%3
        expected_word=lookup[disk,peg,(peg+direction)%3]
        if not np.array_equal(expected_word,seq[start-1:start-1+len(t)]):
            return False
    return True


def checker_check(n,seq,vocab):
    board=list('R'*n+'_'+'B'*n)
    jumps=slides=0
    for word in seq:
        color,start,dest=vocab[int(word)]
        if not (0<=start<=2*n and 0<=dest<=2*n and board[start]==color and board[dest]=='_'):
            return False
        dist=(dest-start)*(1 if color=='R' else -1)
        if dist==2 and board[(dest+start)//2]==('B' if color=='R' else 'R'):
            jumps+=1
        elif dist==1:
            slides+=1
        else:
            return False
        board[start],board[dest]='_',color
    return board==list('B'*n+'_'+'R'*n) and jumps==n*n and slides==2*n


def study(task,func):
    network=Stream(task,func)
    limit=20 if task=='hanoi' else 40
    original=12 if task=='hanoi' else 40
    check=hanoi_check if task=='hanoi' else checker_check
    rows=[]
    modes=('one','short','small_mean','big_sum','deleted','bf16','compact_bf16','suppress_eos')
    ablate={k:dict(cases=0,exact=0,eos=0,wrong=[],first_bad_position=None) for k in modes}
    repeat_stop=0
    for n in range(1,limit+1):
        fast, peak=network.generate(n,'compact')
        assert fast[-1]==network.end and peak<=2048
        seq=fast[:-1]
        assert check(n,seq,network.vocab)
        if len(set(seq))<len(seq):
            repeat_stop+=1
        if n<=original:
            ids=up.prompt(task,network.io,str(n))
            official=up.generate(network.net,ids)
            valid,done,length,best=up.check(task,n,network.io,official)
            assert valid and done and length==best and np.array_equal(seq,official)
        unedited,_=network.generate(n,'mean')
        assert np.array_equal(unedited,fast)
        rows.append(dict(n=n,moves=len(seq),original=int(n<=original),peak=peak,
                    sha256_with_eos=sha256(fast.astype('<u2').tobytes()).hexdigest()))
        if n<=original:
            for k in modes:
                trial,_=network.generate(n,k)
                same=np.array_equal(trial,fast)
                tally=ablate[k]
                tally['cases']+=1
                tally['exact']+=int(same)
                tally['eos']+=int(trial[-1]==network.end)
                if not same:
                    tally['wrong'].append(n)
                    if tally['first_bad_position'] is None:
                        overlap=min(len(trial),len(fast))
                        miss=np.where(trial[:overlap]!=fast[:overlap])[0]
                        tally['first_bad_position']=int(miss[0]) if len(miss) else overlap
    return dict(rows=rows,ablation=ablate,uniform_width=network.signal,loops=network.rounds,
                prefix_bytes=4*network.signal,contains_repeated_word=repeat_stop,
                original_overflows_fp16=network.big>65504)


if __name__=='__main__':
    with kernel() as f:
        tasks={t:study(t,f) for t in ('hanoi','checker')}
    print(json.dumps(dict(tasks=tasks,source=sources('stream.cpp','moves.py'),verified=VERIFIED),
                     indent=2,sort_keys=True,allow_nan=False))
