"""Immutable 12-column bank with HIA-native reads and host-committed row changes."""
import ctypes as ct
from hashlib import sha256
from pathlib import Path
import struct
from itertools import product

Q = 1<<24
FEES = (2,3,6)
EMPTY = bytes(12*48)
READ,SUCCESS,FAIL,MISSING = range(4)
HERE = Path(__file__).resolve().parent
WORD = struct.Struct('<6q')


def column(bank,key):
    return WORD.unpack_from(bank,key*48)


def choice(state):
    d,s,f,u,low,high = state
    return -3 if not d else 1 if low>0 else 0 if high<=0 else -1


def label(key):
    return 'BCD'[key//4]+('_sparse' if key%4>=2 else '_multi')+('_uncertain' if key%2 else '_clear')


def table(bank):
    return {label(k):list(column(bank,k)) for k in range(12)}


class Increment:
    def __init__(self,tmp,weights):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        src = (HERE/'increment.hepta').read_bytes()
        assert len(weights)==1088
        self.weights = weights
        file = Path(tmp)/'increment.so'
        info = build_core(assemble_program(src),file,backend='native',kind='shared',
                          foreign_buffer_exports=(('increment',1<<20),))
        assert info['ok'] and sha256(file.read_bytes()).hexdigest()==info['artifact_sha256']
        self.info = {k:info[k] for k in ['target','implementation_sha256','artifact_sha256',
                                          'core_sha256','machine_text_bytes']}
        self.info.update(source_sha256=sha256(src).hexdigest(),weights_sha256=sha256(weights).hexdigest())
        self.lib = ct.CDLL(str(file.resolve()))
        self.fn = self.lib.increment
        self.fn.argtypes = (ct.c_void_p,ct.c_uint64)*2
        self.fn.restype = ct.c_uint64

    def expected(self,key,d,s,f,u):
        b,a = struct.unpack_from('<q24xq',self.weights,64*FEES[key//4])
        return d,s,f,u,Q*s-b*d,Q*(s+u)-a*d

    def _native(self,bank,key,op):
        if (type(bank) is not bytes or len(bank)!=len(EMPTY) or
            type(key) is not int or type(op) is not int):
            raise ValueError('bank shape')
        # Commands and buffers are constructed locally. Keep all intermediate sums in i64.
        if key in range(12):
            d,s,f,u,*scores = column(bank,key)
            if max(map(abs,(d,s,f,u)))>Q+1 or max(map(abs,scores))>Q**2+1:
                raise ValueError('domain')
        src = self.weights+bank+struct.pack('<2q',key,op)
        x = ct.create_string_buffer(src,len(src))
        y = ct.create_string_buffer(56)
        rc = self.fn(x,len(src),y,56)
        assert not rc and x.raw==src
        return struct.unpack('<7q',y.raw)

    def query(self,bank,key,op=READ):
        code,*raw = self._native(bank,key,op)
        if code==-4:
            raise ValueError('invalid transition')
        before = column(bank,key)
        d,s,f,u,_,_ = before
        assert before==self.expected(key,d,s,f,u)
        assert code==choice(before)
        target = self.expected(key,d+int(op!=READ),s+int(op==SUCCESS),f+int(op==FAIL),u+int(op==MISSING))
        assert tuple(raw)==target
        return code,target

    def commit(self,bank,ops):
        # Read all columns at the original revision. Reject duplicate/reordered stages.
        keys = [key//4 for key,_ in ops]
        if sorted(set(keys))!=keys or any(op==READ for _,op in ops):
            raise ValueError('not a transaction')
        shadow = bytearray(bank)
        for key,op in ops:
            _,row = self.query(bank,key,op)
            WORD.pack_into(shadow,48*key,*row)
        return bytes(shadow)

    def tests(self):
        tested,invalid = 0,0
        for key in range(12):
            for s,f,u in product(range(4),repeat=3):
                state = self.expected(key,s+f+u,s,f,u)
                source = bytearray(EMPTY)
                WORD.pack_into(source,48*key,*state)
                for op in (READ,SUCCESS,FAIL,MISSING):
                    self.query(bytes(source),key,op)
                    tested+=1
            for k in range(6):
                state = [0]*6
                state[k] = 1
                source = bytearray(EMPTY)
                WORD.pack_into(source,48*key,*state)
                assert self._native(bytes(source),key,SUCCESS)[0]==-4
                invalid+=1
            row = self.expected(key,Q,Q,0,0)
            WORD.pack_into(source,48*key,*row)
            assert self.query(bytes(source),key)[0]==1
            assert self._native(bytes(source),key,FAIL)[0]==-4
            invalid+=1
        for key,op in ((-1,0),(12,1),(2,4),(3,-1)):
            assert self._native(EMPTY,key,op)[0]==-4
            invalid+=1
        tx = [[(1,1),(4,4)],[(1,2),(3,1)],[(4,2),(1,1)],[(1,0)]]
        for ops in tx:
            try:
                self.commit(EMPTY,ops)
            except ValueError:
                assert EMPTY==bytes(576)
            else:
                raise AssertionError('invalid transaction')
        return dict(legal=tested,invalid=invalid,rolled_back=len(tx))
