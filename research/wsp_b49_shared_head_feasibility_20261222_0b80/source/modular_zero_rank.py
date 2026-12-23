"""One fixed-prime sufficient full-rank witness for exact dyadic zero rows."""
from fractions import Fraction as F

PRIME=65537
DIMENSION=49


class ModularWork:
    def __init__(self,budget,cap=8000000):
        if cap!=8000000:
            raise ValueError('fixed modular operation cap')
        self.budget,self.cap=budget,cap
        self.operations=0;self.max_input_bits=0;self.max_product_bits=0
        self.dyadic_denominator_inverses={1:1}

    def charge(self,count=1):
        if type(count) is not int or count<0 or self.operations+count>self.cap:
            raise RuntimeError('modular operation cap')
        self.operations+=count
        if self.operations%256<count:
            self.budget()

    def product(self,a,b):
        if not (type(a) is type(b) is int and 0<=a<PRIME and 0<=b<PRIME):
            raise ValueError('fixed finite-field operands')
        self.charge(2)
        value=a*b;self.max_product_bits=max(self.max_product_bits,value.bit_length())
        if value.bit_length()>33:
            raise RuntimeError('fixed modular intermediate extent')
        return value%PRIME

    def inverse(self,a):
        if not type(a) is int or not 0<a<PRIME:
            raise ValueError('nonzero fixed-prime denominator')
        result=1;base=a;power=PRIME-2;steps=0
        while power:
            if power&1:result=self.product(result,base)
            power>>=1;steps+=1
            if power:base=self.product(base,base)
        if steps>16 or self.product(result,a)!=1:
            raise ValueError('bounded exact finite-field inverse')
        return result

    def dyadic(self,x):
        if type(x) is not F:
            raise TypeError('exact dyadic Fraction row coefficient')
        n,d=x.numerator,x.denominator
        bits=max(abs(n).bit_length(),d.bit_length())
        if bits>16384 or d&(d-1):
            raise ValueError('bounded dyadic row coefficient')
        self.max_input_bits=max(self.max_input_bits,bits);self.charge(2)
        a=n%PRIME;b=d%PRIME
        if b==0:raise ValueError('power-of-two denominator remains invertible')
        if b not in self.dyadic_denominator_inverses:
            # 2**16 == -1 mod65537, hence at most32 power-of-two residues.
            if len(self.dyadic_denominator_inverses)>=32:
                raise RuntimeError('fixed dyadic denominator residue cache')
            self.dyadic_denominator_inverses[b]=self.inverse(b)
        return self.product(a,self.dyadic_denominator_inverses[b])


def witness(rows,budget):
    """rows contains (stable_row_id, exact49); zero right sides are contractual.

    A rank below49 is never reported as rational rank deficiency. All row axes
    are checked; after a full-rank basis exists, extra rows need no elimination.
    """
    if type(rows) is not list or len(rows)>1236:
        raise ValueError('complete bounded zero-row list')
    work=ModularWork(budget);basis={};selected=[];seen=set();mapped=0;last=-1
    for row_id,values in rows:
        budget()
        if type(row_id) is not int or row_id in seen or not last<row_id<1236:
            raise ValueError('unique ordered source row identity')
        seen.add(row_id);last=row_id
        if len(values)!=DIMENSION or any(type(v) is not F for v in values):
            raise ValueError('complete exact49 zero equality row')
        if any(max(abs(v.numerator).bit_length(),v.denominator.bit_length())>16384 or
               v.denominator&(v.denominator-1) for v in values):
            raise ValueError('bounded dyadic input row')
        work.max_input_bits=max(work.max_input_bits,max(
            max(abs(v.numerator).bit_length(),v.denominator.bit_length()) for v in values))
        if len(basis)==DIMENSION:
            continue
        original=[work.dyadic(v) for v in values];mapped+=1
        current=original.copy()
        for pivot in sorted(basis):
            factor=current[pivot]
            if factor:
                for j in range(pivot,DIMENSION):
                    product=work.product(factor,basis[pivot][j]);work.charge(2)
                    current[j]=(current[j]-product)%PRIME
        pivot=next((j for j,x in enumerate(current) if x),None)
        if pivot is None:
            continue
        inv=work.inverse(current[pivot])
        for j in range(pivot,DIMENSION):current[j]=work.product(current[j],inv)
        if current[pivot]!=1 or any(current[j] for j in range(pivot)):
            raise ValueError('canonical forward finite-field pivot row')
        basis[pivot]=current
        selected.append(dict(source_row=row_id,pivot=pivot,original_mod_row=original,
                             normalized_pivot_row=current.copy()))
    budget()
    return dict(prime=PRIME,dimension=DIMENSION,zero_rows_seen=len(rows),mapped_rows=mapped,
                modular_rank=len(basis),full_rational_rank_proved=len(basis)==DIMENSION,
                modular_deficiency_does_not_prove_rational_deficiency=True,
                pivot_columns=sorted(basis),selected_rows=selected,
                modular_operations=work.operations,operation_cap=work.cap,
                max_input_integer_bits=work.max_input_bits,max_modular_product_bits=work.max_product_bits,
                no_additional_prime=True,no_candidate_parameters=True)
