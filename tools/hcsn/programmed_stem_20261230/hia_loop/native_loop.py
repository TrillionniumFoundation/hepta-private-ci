"""No host address selection, score arithmetic, comparison or conditional write."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
K = 1025
PINS = {
    '../hia_feedback/native.py': '7da7d4197a2bc9368beeb58d5c3966a07045ae9ad494d8de358bd65c3ff06fb5',
    '../hia_feedback/posterior.py': '8684e91d7330c38653271425a8b1e2fb5a25128a6fea829cd7ef35c2e90ac464',
    '../hia_feedback/HIA_RECEIPT.json': '1b4520e706a69da8ea86bacd6ac10db15863492c8308ec0cc49c51a28ff1e30c',
    '../loop_field/LOCK.json': 'acdd15440f8c6ad6e782f00c64169e50c6e3322cd647866973314238d16ecea9',
    '../loop_action/LOCK.json': 'b29413c8cc3920d825cf4ed6371d9fd5ba5252c83800a3b4d7543b2ea8e55edb',
    '../clock_spans/LOCK.json': '120d832b638e24630b0307cb8ca732d80ce55c3eb356c6a45c107ff422cc9f73',
}


def require(ok,label):
    if not ok:
        raise ValueError(label)


def check_pins():
    for name,pin in PINS.items():
        require(hashlib.sha256((HERE/name).read_bytes()).hexdigest()==pin,'source drift '+name)
    for folder,field in (('loop_field','source_hashes'),('loop_action','hashes'),('clock_spans','sources')):
        path = HERE.parent/folder
        for name,pin in json.loads((path/'LOCK.json').read_bytes())[field].items():
            if name.startswith('../calendar_eval/'):
                continue   # not imported or used
            if name.endswith(('.py','.c','WEIGHTS.json','LOCK.json')):
                require(hashlib.sha256((path/name).read_bytes()).hexdigest()==pin,'dependency drift '+name)
    receipt = json.loads((HERE/'../hia_feedback/HIA_RECEIPT.json').read_bytes())
    require(receipt['contract']=='hepta.hia.agent-native.v1','contract')
    for opname in ('gate_q48','mass_q24'):
        row = receipt[opname]
        require(row['backend']=='hia-direct' and row['adopted'] is False,'backend')
        require(all(row['claims'][k]=='proved' for k in
                    ('core_admission','behavior_equivalence','encoding_check','lowering_refinement')),
                'missing receipt claim')
    return receipt


def load():
    receipt = check_pins()
    from hia_feedback import native
    from hia_feedback import posterior
    for module in (native,posterior):
        require(Path(module.__file__).resolve()==HERE.parent/'hia_feedback'/Path(module.__file__).name,
                'loader location')
    for opname,(raw,core,image) in native.PINS.items():
        require(receipt[opname]['canonical_core_sha256']==core and receipt[opname]['elf_sha256']==image,
                'receipt mismatch')
    require(native.Q==1<<24 and native.S==1<<48,'incorrect integer domain')
    # Public constructor checks Linux x86-64 and all Core, canonical, ELF digests.
    return native.Native()


def eq(g,i,x):
    return g(g(1,g(i,x)),g(x,i))


def select(m,bit,keep,new,old):
    return m(bit,new,1,m(keep,old,1,0))


def propose(g,m,source,a,b,w,hit):
    plus = m(K,b,1,m(K,w,1,source))
    minus = m(K,a,1,m(8*K+1,hit,1,K))
    return g(plus,minus)


def strict(g,offer,old):
    d = g(offer,old)
    return g(d,g(d,1))


class Decoder:
    """One immutable instruction schedule. HIA performs the data-dependent operations."""
    def __init__(self):
        self.ops = load()

    def run(self,length,hits,*,collect=False):
        from loop_field.network import tape
        # Original validator admits only n<=1024, m<=1049600 and 10<=w<=16.
        control = tape(length,hits).tolist()
        addresses = range(length+1)
        score,left,ident = [1]+[0]*length,[0]*(length+1),[0]*(length+1)
        dst = [0]*(length+1)
        cursor = length
        outputs = []
        trace = None
        if collect:
            import numpy as np
            trace = np.empty((len(control),3*(length+1)+2),dtype=np.int64)
        g,m = self.ops.gate,self.ops.mass
        for tick,(a,b,w,hit,tag,rev) in enumerate(control):
            target = m(cursor,rev,1,b)
            source = old = pointer = emitted = 0
            for j in addresses:
                addr = eq(g,j,a)
                mark = eq(g,j,target)
                dst[j] = mark
                source = m(addr,score[j],1,source)
                old = m(mark,score[j],1,old)
                pointer = m(mark,left[j],1,pointer)
                emitted = m(mark,ident[j],1,emitted)
            offer = propose(g,m,source,a,b,w,hit)
            better = strict(g,offer,old)
            for j in addresses:
                bit = m(dst[j],better,1,0)
                keep = g(1,bit)
                score[j] = select(m,bit,keep,offer,score[j])
                left[j] = select(m,bit,keep,a,left[j])
                ident[j] = select(m,bit,keep,tag,ident[j])
            cursor = select(m,rev,g(1,rev),pointer,cursor)
            pulse = m(rev,emitted,1,0)
            outputs.append(pulse)
            if collect:
                trace[tick] = score+left+ident+[cursor,pulse]
        return outputs,trace

    def ids(self,length,hits):
        tape,_ = self.run(length,hits)
        return tuple(i-1 for i in reversed(tape) if i)

    def decode(self,length,hits):
        return [hits[i] for i in self.ids(length,hits)]
