"""Exact arithmetic for read-only saved F32 feature geometry; no model imports."""
from fractions import Fraction as F
import functools, math, struct

def ratio(x):
    x=F(x);return [x.numerator,x.denominator]

def round_int(x):
    q,r=divmod(x.numerator,x.denominator)
    return q+int(2*r>x.denominator or (2*r==x.denominator and q%2))

def f32_bits(x):
    x=F(x)
    if not x:return 0
    sign=0x80000000 if x<0 else 0;x=abs(x)
    e=x.numerator.bit_length()-x.denominator.bit_length()
    if x<F(2)**e:e-=1
    if e<-126:
        m=round_int(x*2**149)
        return sign+m
    m=round_int(x*F(2)**(23-e))
    if m==2**24:m=2**23;e+=1
    if e>127:raise ValueError('binary32 overflow')
    assert 2**23<=m<2**24
    return sign|((e+127)<<23)|(m-2**23)

def from_bits(bits):
    v=struct.unpack('<f',struct.pack('<I',bits))[0]
    if not math.isfinite(v):raise ValueError('nonfinite input word')
    return F(v)

def words(hex_string):
    raw=bytes.fromhex(hex_string)
    assert len(raw)==64
    return tuple(struct.unpack('<16I',raw))

@functools.lru_cache(None)
def ideal_tanh_word(bits):
    x=from_bits(bits)
    if abs(x)>2:raise ValueError('fixed enclosure domain abs(x)<=2')
    if not x:return 0,F(0),F(0),F(0)
    t=2*abs(x);term=F(1);s=term
    for k in range(1,81):
        term=term*t/k;s+=term
    nxt=term*t/81
    upper=s+nxt/(1-t/82)
    low=(s-1)/(s+1);high=(upper-1)/(upper+1)
    if x<0:low,high=-high,-low
    a,b=f32_bits(low),f32_bits(high)
    if a!=b:raise ArithmeticError('fixed degree80 does not resolve F32 rounding')
    rounded=from_bits(a);err=max(abs(rounded-low),abs(rounded-high))
    return a,low,high,err

def matrix_units(rows):
    vals=[[from_bits(b) for b in row]+[F(1)] for row in rows]
    den=max(v.denominator for row in vals for v in row)
    assert den&(den-1)==0
    units=[[int(v*den) for v in row] for row in vals]
    assert all(F(i,den)==v for row,ur in zip(vals,units) for v,i in zip(row,ur))
    return units,den

def rank_exact(units):
    p=2147483647;n=len(units[0]);a=[[v%p for v in row] for row in units]
    ids=list(range(len(a)));rank=0;pivots=[]
    for col in range(n):
        hit=next((i for i in range(rank,len(a)) if a[i][col]),None)
        if hit is None:continue
        a[rank],a[hit]=a[hit],a[rank];ids[rank],ids[hit]=ids[hit],ids[rank]
        pivot=a[rank][col];inv=pow(pivot,-1,p)
        a[rank]=[(v*inv)%p for v in a[rank]]
        for i in range(rank+1,len(a)):
            f=a[i][col]
            if f:a[i]=[(u-f*v)%p for u,v in zip(a[i],a[rank])]
        pivots.append({'row':ids[rank],'column':col,'pivot_mod_p':pivot});rank+=1
    result={'modulus':p,'modular_rank':rank,'pivots':pivots}
    if rank==n:
        result.update(exact_rank=n,proof='nonzero17-column minor modulo the stated prime')
        return result
    a=[[F(v) for v in row] for row in units];r=0
    for c in range(n):
        hit=next((i for i in range(r,len(a)) if a[i][c]),None)
        if hit is None:continue
        a[r],a[hit]=a[hit],a[r];q=a[r][c]
        a[r]=[v/q for v in a[r]]
        for i in range(r+1,len(a)):
            f=a[i][c]
            if f:a[i]=[u-f*v for u,v in zip(a[i],a[r])]
        r+=1
    result.update(exact_rank=r,proof='exact Fraction elimination; modular rank is only a lower bound')
    return result

def grams(units,den,label_lengths):
    n=len(units);d=len(units[0]);scale=den*den
    gram=[];weighted=[]
    for j in range(d):
        gram.append([ratio(F(sum(row[j]*row[k] for row in units),n*scale)) for k in range(d)])
        weighted.append([ratio(sum((F(row[j]*row[k],n*scale*(L+1)) for row,L in zip(units,label_lengths)),F(0))) for k in range(d)])
    return {'normalized_gram':gram,'first_token_CE_weighted_gram':weighted,'first_token_weights':'1/(152*(label_byte_length+1)); margin-term Gram uses1/152'}

def anova(units,den):
    assert len(units)==152
    a=[[row[:16] for row in units[19*c:19*(c+1)]] for c in range(8)]
    grand=[sum(a[c][s][j] for c in range(8) for s in range(19)) for j in range(16)]
    total=F(sum(v*v for c in a for row in c for v in row))-sum((F(v*v,152) for v in grand),F(0))
    cx=sum((F(sum(a[c][s][j] for s in range(19))**2,19) for c in range(8) for j in range(16)),F(0))-sum((F(v*v,152) for v in grand),F(0))
    sx=sum((F(sum(a[c][s][j] for c in range(8))**2,8) for s in range(19) for j in range(16)),F(0))-sum((F(v*v,152) for v in grand),F(0))
    ix=total-cx-sx
    assert min(total,cx,sx,ix)>=0 and total>0
    return {key:{'exact_squared_energy':ratio(v/(den*den)),'fraction_of_centered_total':float(v/total)} for key,v in (('between_context',cx),('between_site_position',sx),('interaction',ix),('total',total))}

def pair_bounds(rows,site_records,labels):
    units,den=matrix_units(rows);pairs=[]
    for ca in range(8):
        for cb in range(ca+1,8):
            c,d=ca+8,cb+8;ta=tuple(labels[c])+(256,);tb=tuple(labels[d])+(256,)
            conflicts=[j for j in range(min(len(ta),len(tb))) if ta[j]!=tb[j]]
            rec={'context_pair':[c,d],'conflicting_active_positions':conflicts,'first_byte_conflict':ta[0]!=tb[0]}
            for label,sign in (('all',None),('sign0',0),('sign_minus',-1),('sign_plus',1)):
                ia=[i for i in range(19*ca,19*(ca+1)) if sign is None or site_records[i]['sign']==sign]
                ib=[i for i in range(19*cb,19*(cb+1)) if sign is None or site_records[i]['sign']==sign]
                dist,i,j=min((sum(abs(x-y) for x,y in zip(units[i][:16],units[j][:16])),i,j) for i in ia for j in ib)
                rec[label]={'site_rows':[i,j],'signs':[site_records[i]['sign'],site_records[j]['sign']],'l1_exact':ratio(F(dist,den)),'margin_upper_exact':ratio(F(4*dist,den)),'margin_upper':float(F(4*dist,den))}
            pairs.append(rec)
    return pairs
