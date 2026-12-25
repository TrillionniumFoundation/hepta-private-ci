"""Exact three-row arithmetic and deterministic elimination; no work on import."""
import struct,time
from fractions import Fraction as F

def need(ok,message):
    if not ok:raise ValueError(message)

class Arithmetic:
    def __init__(self,cpu_stop,wall_stop,max_bits=16384,max_ops=100000):
        self.cpu_stop=cpu_stop;self.wall_stop=wall_stop;self.wall0=time.monotonic()
        self.max_bits=max_bits;self.max_ops=max_ops
        self.counts={k:0 for k in ("add","sub","mul","div","neg","compare",
                                  "decoded_f64_words","model_json_f64_words",
                                  "dot49","gauss_calls","gauss_pivots","gauss_row_swaps")}
        self.dots={};self.max_num_bits=0;self.max_den_bits=0;self.max_num_at=None;self.max_den_at=None
    def budget(self):
        need(time.process_time()<self.cpu_stop,"fixed absolute child CPU threshold")
        need(time.monotonic()-self.wall0<self.wall_stop,"fixed arithmetic wall threshold")
        need(sum(self.counts[k] for k in ("add","sub","mul","div","neg","compare"))<=self.max_ops,
             "finite rational scalar operation cap")
    def record(self,q,label):
        need(type(q) is F,"normalized Fraction result")
        nb=abs(q.numerator).bit_length();db=q.denominator.bit_length()
        need(nb<=self.max_bits and db<=self.max_bits,"fixed normalized rational capacity")
        if nb>self.max_num_bits:self.max_num_bits=nb;self.max_num_at=label
        if db>self.max_den_bits:self.max_den_bits=db;self.max_den_at=label
        self.budget();return q
    def add(self,a,b,label="add"):
        self.counts["add"]+=1;return self.record(a+b,label)
    def sub(self,a,b,label="sub"):
        self.counts["sub"]+=1;return self.record(a-b,label)
    def mul(self,a,b,label="mul"):
        self.counts["mul"]+=1;return self.record(a*b,label)
    def div(self,a,b,label="div"):
        need(self.cmp(b,F(0),"ne"),"nonzero exact divisor")
        self.counts["div"]+=1;return self.record(a/b,label)
    def neg(self,a,label="neg"):
        self.counts["neg"]+=1;return self.record(-a,label)
    def cmp(self,a,b,op):
        self.counts["compare"]+=1;self.budget()
        if op=="eq":return a==b
        if op=="ne":return a!=b
        if op=="ge":return a>=b
        if op=="gt":return a>b
        if op=="le":return a<=b
        if op=="lt":return a<b
        raise ValueError("fixed comparator")
    def dot49(self,a,b,phase):
        need(len(a)==len(b)==49,"exact 49-coordinate dot")
        self.counts["dot49"]+=1;self.dots[phase]=self.dots.get(phase,0)+1
        total=F(0)
        for j,(x,y) in enumerate(zip(a,b)):
            total=self.add(total,self.mul(x,y,phase+" product "+str(j)),phase+" sum "+str(j))
        return total
    def f64_word(self,raw,label):
        need(type(raw) is bytes and len(raw)==8,"one F64 storage word")
        u=int.from_bytes(raw,"little");sign=-1 if u>>63 else 1
        exponent=(u>>52)&2047;fraction=u&((1<<52)-1)
        need(exponent!=2047,"finite original F64 word")
        if exponent:
            mantissa=(1<<52)|fraction;power=exponent-1023-52
        else:
            mantissa=fraction;power=-1074
        numerator=sign*mantissa
        q=F(numerator<<power,1) if power>=0 else F(numerator,1<<(-power))
        self.counts["decoded_f64_words"]+=1
        return self.record(q,label)
    def json_word(self,value,label):
        need(type(value) in (float,int),"original JSON numeric leaf")
        raw=struct.pack("<d",value)
        self.counts["model_json_f64_words"]+=1
        return self.f64_word(raw,label),raw.hex()
    def summary(self):
        return {"counts":dict(self.counts),"dot49_by_phase":dict(self.dots),
                "normalized_fraction_max_num_bits":self.max_num_bits,
                "normalized_fraction_max_den_bits":self.max_den_bits,
                "max_num_at":self.max_num_at,"max_den_at":self.max_den_at,
                "internal_unreduced_integer_capacity_measured":False,
                "integer_decode_bit_ops_and_json_io_counted_by_child_CPU_not_scalar_counter":True,
                "max_normalized_bits_limit":self.max_bits,"max_scalar_ops_limit":self.max_ops}

def solve_small_gram(A,b,arith,label):
    """Exact first-nonzero-pivot Gauss-Jordan. Singular systems are never inverted."""
    n=len(b);need(1<=n<=3 and len(A)==n and all(len(row)==n for row in A),"1..3 square system")
    arith.counts["gauss_calls"]+=1
    M=[list(row)+[rhs] for row,rhs in zip(A,b)]
    pivot_cols=[];pivot_original_rows=[];order=list(range(n));r=0
    for col in range(n):
        pivot=next((i for i in range(r,n) if arith.cmp(M[i][col],F(0),"ne")),None)
        if pivot is None:continue
        if pivot!=r:
            M[r],M[pivot]=M[pivot],M[r];order[r],order[pivot]=order[pivot],order[r]
            arith.counts["gauss_row_swaps"]+=1
        pivot_cols.append(col);pivot_original_rows.append(order[r])
        arith.counts["gauss_pivots"]+=1
        divisor=M[r][col]
        for j in range(col,n+1):M[r][j]=arith.div(M[r][j],divisor,label+" pivot row")
        for i in range(n):
            if i==r:continue
            factor=M[i][col]
            if arith.cmp(factor,F(0),"eq"):continue
            for j in range(col,n+1):
                M[i][j]=arith.sub(M[i][j],arith.mul(factor,M[r][j],label+" elimination product"),
                                   label+" elimination subtraction")
        r+=1
    inconsistent=any(all(arith.cmp(x,F(0),"eq") for x in row[:n])
                     and arith.cmp(row[n],F(0),"ne") for row in M)
    answer={"dimension":n,"rank":r,"pivot_columns":pivot_cols,
            "pivot_original_rows":pivot_original_rows,"augmented_inconsistent":inconsistent,
            "rref":M,"solution":None}
    if r==n:
        need(pivot_cols==list(range(n)) and not inconsistent,"complete exact square solve")
        answer["solution"]=[M[i][n] for i in range(n)]
    return answer

def small_matvec(K,x,arith,label):
    need(len(K)==len(x)==3 and all(len(row)==3 for row in K),"complete 3x3 coefficient matrix")
    out=[]
    for i in range(3):
        total=F(0)
        for j in range(3):total=arith.add(total,arith.mul(K[i][j],x[j],label+" product"),label+" sum")
        out.append(total)
    return out

def weighted_sum3(a,b,arith,label):
    need(len(a)==len(b)==3,"three scalar entries")
    value=F(0)
    for i in range(3):value=arith.add(value,arith.mul(a[i],b[i],label+" product"),label+" sum")
    return value

def exact_json(value):
    if type(value) is F:return {"numerator":str(value.numerator),"denominator":str(value.denominator)}
    if isinstance(value,dict):return {k:exact_json(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):return [exact_json(v) for v in value]
    return value

