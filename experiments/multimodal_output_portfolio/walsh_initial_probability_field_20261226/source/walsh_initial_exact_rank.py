"""Bounded exact four-dimensional rank test for natural Walsh rows 0:392.

This module evaluates a declared linear-algebra condition on retained binary64
embedding words. It neither normalizes inputs nor evaluates a model/quality.
All integer arithmetic is bounded; a resource refusal is not a rank verdict.
"""
import math
import numpy as np

MAX_INTEGER_BITS=16384
MAX_INTEGER_OPERATIONS=120000
MAX_DENOMINATOR_EXPONENT=1074
MAX_MARGIN_DENOMINATOR=65536

class ExactBudget:
    def __init__(self):
        self.operations=0
        self.peak_integer_bits=0
    def check(self,v):
        if type(v) is not int:raise TypeError("Exact integer arithmetic")
        bits=abs(v).bit_length()
        self.peak_integer_bits=max(self.peak_integer_bits,bits)
        if bits>MAX_INTEGER_BITS:raise ValueError("Exact integer bit budget")
        return v
    def count(self):
        self.operations+=1
        if self.operations>MAX_INTEGER_OPERATIONS:
            raise ValueError("Exact integer operation budget")
    def add(self,a,b):
        self.count();return self.check(a+b)
    def sub(self,a,b):
        self.count();return self.check(a-b)
    def mul(self,a,b):
        self.count();return self.check(a*b)
    def shift(self,a,k):
        if not 0<=k<=MAX_DENOMINATOR_EXPONENT:raise ValueError("Bounded dyadic shift")
        self.count();return self.check(a<<k)
    def divide(self,a,b):
        if b==0:raise ZeroDivisionError("Nonzero Bareiss pivot")
        self.count();q,r=divmod(a,b)
        if r:raise ArithmeticError("Fraction-free division must be exact")
        return self.check(q)

def _fwht512_integer(v,budget):
    x=list(v);step=1
    while step<512:
        for start in range(0,512,2*step):
            for k in range(step):
                a=x[start+k];b=x[start+k+step]
                x[start+k]=budget.add(a,b)
                x[start+k+step]=budget.sub(a,b)
        step*=2
    return x

def _determinant(matrix,budget):
    """Fraction-free Bareiss determinant, with explicit zero-pivot row swaps."""
    n=len(matrix)
    if n==1:return matrix[0][0]
    a=[list(row) for row in matrix];previous=1;sign=1
    for k in range(n-1):
        if a[k][k]==0:
            other=next((i for i in range(k+1,n) if a[i][k]!=0),None)
            if other is None:return 0
            a[k],a[other]=a[other],a[k];sign=-sign
        pivot=a[k][k]
        for i in range(k+1,n):
            for j in range(k+1,n):
                top=budget.sub(budget.mul(pivot,a[i][j]),
                               budget.mul(a[i][k],a[k][j]))
                a[i][j]=budget.divide(top,previous)
        for i in range(k+1,n):a[i][k]=0
        previous=pivot
    return budget.mul(sign,a[n-1][n-1])

def fixed_missing_gate(embedding,*,margin_num=0,margin_den=1):
    """Test K - delta D positive definite exactly, delta=margin_num/margin_den.

    Input has shape (4,768), little-endian finite F64, absolute words <=2.
    The caller supplies the declared nonzero-radius embedding-domain admission.
    Actual input words and the fixed row order determine every integer below.
    No missing coordinate direction is admitted by this function.
    """
    if (type(embedding) is not np.ndarray or embedding.shape!=(4,768)
            or embedding.dtype!=np.dtype("<f8") or not np.isfinite(embedding).all()):
        raise ValueError("Four retained finite binary64 embedding blocks")
    if np.any(np.abs(embedding)>2):
        raise ValueError("Declared bounded embedding domain")
    if (type(margin_num) is not int or type(margin_den) is not int
            or not 0<=margin_num<margin_den<=MAX_MARGIN_DENOMINATOR
            or math.gcd(margin_num,margin_den)!=1):
        raise ValueError("Canonical predeclared rational margin in [0,1)")
    budget=ExactBudget();columns=[];norms=[];exponents=[]
    for modality in range(4):
        ratios=[float(x).as_integer_ratio() for x in embedding[modality]]
        powers=[d.bit_length()-1 for _,d in ratios]
        if any(d!=(1<<power) for (_,d),power in zip(ratios,powers)):
            raise ValueError("Stored binary64 dyadic ratio")
        exponent=max(powers)
        if exponent>MAX_DENOMINATOR_EXPONENT:
            raise ValueError("Binary64 denominator exponent bound")
        words=[budget.shift(a,exponent-power)
               for (a,_),power in zip(ratios,powers)]
        norm=0
        folded=[0]*512
        for k,value in enumerate(words):
            norm=budget.add(norm,budget.mul(value,value))
            at=(768*modality+k)%512
            folded[at]=budget.add(folded[at],value)
        if norm<=0:raise ValueError("Four nonzero-radius embedding blocks")
        transformed=_fwht512_integer(folded,budget)
        columns.append(transformed[:392]);norms.append(norm);exponents.append(exponent)
    gram=[[0]*4 for _ in range(4)]
    for i in range(4):
        for j in range(i,4):
            value=0
            for k in range(392):
                value=budget.add(value,budget.mul(columns[i][k],columns[j][k]))
            gram[i][j]=gram[j][i]=value
    matrix=[[0]*4 for _ in range(4)]
    for i in range(4):
        for j in range(4):
            diagonal=budget.mul(3072*(margin_den-margin_num),norms[i]) if i==j else 0
            matrix[i][j]=budget.sub(diagonal,budget.mul(margin_den,gram[i][j]))
    minors=[_determinant([row[:k] for row in matrix[:k]],budget)
            for k in range(1,5)]
    passed=all(value>0 for value in minors)
    return {
        "schema":"hepta.walsh.fixed-missing.exact-rank.v1",
        "domain":"four nonzero-radius embedding spheres; missing fixed",
        "natural_rows":[0,391],
        "margin":{"numerator":margin_num,"denominator":margin_den},
        "dyadic_denominator_exponents":exponents,
        "norm_numerators":[str(v) for v in norms],
        "integer_gram":[[str(v) for v in row] for row in gram],
        "integer_margin_matrix":[[str(v) for v in row] for row in matrix],
        "leading_principal_minors":[str(v) for v in minors],
        "positive_definite":passed,
        "local_rank392_proved":passed,
        "failure_interpretation":"nonpositive minor fails this declared margin; no global profile verdict",
        "resource_refusal_is_not_rank_verdict":True,
        "integer_operations":budget.operations,
        "peak_integer_bits":budget.peak_integer_bits,
        "operation_limit":MAX_INTEGER_OPERATIONS,
        "bit_limit":MAX_INTEGER_BITS,
        "quality_or_encoder_controllability_claim":False
    }
