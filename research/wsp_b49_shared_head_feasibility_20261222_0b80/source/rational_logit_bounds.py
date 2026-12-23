"""Bounded rational enclosures of log((1+c)/(1-c)); no floating log call."""
from fractions import Fraction as F


class RationalLogitBounds:
    def __init__(self, work, budget, *, grid_bits=120, series_bits=136, max_terms=64):
        if (grid_bits,series_bits,max_terms)!=(120,136,64):
            raise ValueError('one fixed logarithm enclosure contract')
        self.work,self.budget=work,budget
        self.grid_bits,self.series_bits,self.max_terms=grid_bits,series_bits,max_terms
        self.cache={};self.calls=self.series_calls=self.total_terms=0
        self.max_terms_used=self.max_binary_exponent=0
        self.log_two=self._unit_log(F(2))

    def _unit_log(self, x):
        w=self.work;self.budget();w.value(x)
        if not F(1)<=x<=F(2):
            raise ValueError('range-reduced logarithm in [1,2]')
        self.series_calls+=1
        if x==1:
            return F(0),F(0)
        z=w.div(w.sub(x,F(1)),w.add(x,F(1)))
        if not F(0)<=z<=F(1,3):
            raise ValueError('bounded atanh parameter')
        z2=w.mul(z,z);one_minus=w.sub(F(1),z2)
        power=z;partial=F(0);threshold=F(1,1<<self.series_bits)
        for terms in range(1,self.max_terms+1):
            self.budget()
            partial=w.add(partial,w.div(power,F(2*terms-1)))
            power=w.mul(power,z2)
            low=w.mul(F(2),partial)
            tail=w.div(w.mul(F(2),power),w.mul(F(2*terms+1),one_minus))
            high=w.add(low,tail)
            self.total_terms+=1
            self.max_terms_used=max(self.max_terms_used,terms)
            if tail<=threshold:
                return low,high
        raise RuntimeError('rational logarithm fixed series budget exhausted')

    def _dyadic_outward(self, low, high):
        w=self.work;unit=1<<self.grid_bits
        a=w.mul(low,F(unit));b=w.mul(high,F(unit))
        # These integer divisions have bounded operands established by value().
        w.debit(max(abs(a.numerator).bit_length(),a.denominator.bit_length()))
        lo=a.numerator//a.denominator
        w.debit(max(abs(b.numerator).bit_length(),b.denominator.bit_length()))
        hi=-((-b.numerator)//b.denominator)
        result=(w.value(F(lo,unit)),w.value(F(hi,unit)))
        if not result[0]<=low<=high<=result[1]:
            raise ValueError('directed rational grid enclosure')
        if w.sub(result[1],result[0])>F(1,1<<118):
            raise RuntimeError('fixed final logarithm width exceeded')
        return result

    def bounds(self, c):
        self.budget();self.work.value(c);self.calls+=1
        if not F(0)<=c<F(1):
            raise ValueError('finite threshold c in [0,1)')
        if c==0:
            return F(0),F(0)
        if c in self.cache:
            return self.cache[c]
        if len(self.cache)>=1236:
            raise RuntimeError('one fixed support threshold cache bound')
        w=self.work
        ratio=w.div(w.add(F(1),c),w.sub(F(1),c))
        exponent=ratio.numerator.bit_length()-ratio.denominator.bit_length()
        if not 0<=exponent<=2048:
            raise RuntimeError('bounded binary logarithm range reduction')
        scale=w.value(F(1<<exponent))
        if ratio<scale:
            exponent-=1;scale=w.value(F(1<<exponent))
        reduced=w.div(ratio,scale)
        if not 1<=reduced<2:
            raise ValueError('exact binary range reduction')
        lo,hi=self._unit_log(reduced)
        lo=w.add(w.mul(F(exponent),self.log_two[0]),lo)
        hi=w.add(w.mul(F(exponent),self.log_two[1]),hi)
        result=self._dyadic_outward(lo,hi)
        self.max_binary_exponent=max(self.max_binary_exponent,exponent)
        self.cache[c]=result
        return result

    def result(self):
        return dict(calls=self.calls,unique_thresholds=len(self.cache),
                    series_calls=self.series_calls,total_terms=self.total_terms,
                    max_terms_used=self.max_terms_used,max_binary_exponent=self.max_binary_exponent,
                    grid_bits=self.grid_bits,series_bits=self.series_bits,max_terms=self.max_terms,
                    floating_log_calls=0,comparisons_have_bounded_fraction_operands=True)
