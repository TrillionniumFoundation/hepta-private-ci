"""Pure exact verification of a box separator for sealed rounded CSR rows.

This module does not import NumPy/SciPy, construct weights, or solve an LP.
The caller must bind the original successful solver_row provenance before
interpreting omitted coefficients and stored zero bounds as exact zero.
"""
from fractions import Fraction as F
import struct

SIGN=1<<63
FRAC=(1<<52)-1
ONE=0x3ff0000000000000
MAX_ROWS=4569
MAX_COLUMNS=147
MAX_NNZ=202321


def need(value,message):
    if not value:raise ValueError(message)


def finite_word(word):
    need(type(word) is int and 0<=word<(1<<64),'unsigned binary64 word')
    need(((word>>52)&2047)!=2047,'finite binary64 word')


def exact_word(word,work):
    finite_word(word)
    exponent=(word>>52)&2047
    integer=word&FRAC
    if exponent:
        integer|=1<<52
        power=exponent-1023-52
    else:
        power=-1074
    if word&SIGN:integer=-integer
    # Bounds here follow directly from binary64, before integer allocation.
    need(-1074<=power<=971 and abs(integer).bit_length()<=53,'fixed word integer extent')
    work.debit(2100)
    answer=F(integer<<power,1) if power>=0 else F(integer,1<<(-power))
    return work.value(answer)


def neighbors(word,work,*,zero_is_exact):
    finite_word(word)
    magnitude=word&~SIGN
    need(magnitude<=ONE,'normalized original coefficient absolute value at most one')
    if magnitude==0:
        need(zero_is_exact,'nonzero original CSR coefficients cannot round to zero')
        return F(0),F(0)
    lower=word+1 if word&SIGN else word-1
    upper=word-1 if word&SIGN else word+1
    # Neighbor construction uses only word arithmetic, no host nextafter/FP.
    return exact_word(lower,work),exact_word(upper,work)


def decode_csr(data_raw,columns_raw,rowptr_raw,bounds_raw,*,rows,columns):
    need(type(rows) is int and 1<=rows<=MAX_ROWS and
        type(columns) is int and 1<=columns<=MAX_COLUMNS,'fixed finite matrix shape')
    need(all(type(b) is bytes for b in (data_raw,columns_raw,rowptr_raw,bounds_raw)),
        'immutable original array byte strings')
    need(len(data_raw)%8==0 and len(data_raw)//8<=MAX_NNZ,'bounded data extent')
    nnz=len(data_raw)//8
    need(len(columns_raw)==4*nnz and len(rowptr_raw)==4*(rows+1) and
        len(bounds_raw)==8*rows,'full original matrix axis extents')
    data=struct.unpack('<'+'Q'*nnz,data_raw)
    indices=struct.unpack('<'+'i'*nnz,columns_raw)
    pointers=struct.unpack('<'+'i'*(rows+1),rowptr_raw)
    bounds=struct.unpack('<'+'Q'*rows,bounds_raw)
    need(pointers[0]==0 and pointers[-1]==nnz,'complete CSR pointers')
    for i in range(rows):
        a,z=pointers[i:i+2]
        need(0<=a<=z<=nnz and z-a<=98,'bounded original row extent')
        previous=-1
        for k in range(a,z):
            j=indices[k];need(previous<j<columns,'sorted unique valid original columns');previous=j
            finite_word(data[k]);magnitude=data[k]&~SIGN
            need(0<magnitude<=ONE,'nonzero finite normalized CSR coefficient')
        finite_word(bounds[i]);need((bounds[i]&~SIGN)<=ONE,'finite normalized bound')
    return dict(data=data,indices=indices,pointers=pointers,bounds=bounds,
        rows=rows,columns=columns,nonzeros=nnz)


def verify(matrix,lambda_raw,work):
    """Any exact nonnegative lambda suffices; no status/objective/t is read."""
    rows,columns=matrix['rows'],matrix['columns']
    need(type(lambda_raw) is bytes and len(lambda_raw)==8*rows,'one raw lambda word per row')
    words=struct.unpack('<'+'Q'*rows,lambda_raw)
    multipliers=[]
    for word in words:
        value=exact_word(word,work)
        need(value>=0,'negative multiplier is rejected, never clipped')
        multipliers.append(value)
    lower=[F(0)]*columns
    upper=F(0);active_rows=visited_nonzeros=0
    for i,value in enumerate(multipliers):
        work.tick()
        if value==0:continue
        active_rows+=1
        _,upper_bound=neighbors(matrix['bounds'][i],work,zero_is_exact=True)
        upper=work.add(upper,work.mul(value,upper_bound))
        for k in range(matrix['pointers'][i],matrix['pointers'][i+1]):
            low,_=neighbors(matrix['data'][k],work,zero_is_exact=False)
            j=matrix['indices'][k]
            lower[j]=work.add(lower[j],work.mul(value,low));visited_nonzeros+=1
    lower_box_minimum=work.sum(min(F(0),value) for value in lower)
    delta=work.sub(lower_box_minimum,upper)
    return dict(complete=True,verified=delta>0,delta_lower=delta,
        lambda_sum_exact=work.sum(multipliers),lambda_positive_count=active_rows,
        lambda_zero_count=rows-active_rows,lambda_clipped=False,
        exact_lambda_normalization_required=False,
        lower_weighted_columns=lower,upper_weighted_bound=upper,
        lower_box_minimum=lower_box_minimum,visited_nonzeros=visited_nonzeros,
        rows=rows,columns=columns,nonzeros=matrix['nonzeros'],
        scope='original exact normalized Au<=b, u in [0,1], original fixed sufficient margin only',
        solver_status_or_optimality_used=False,solver_t_used=False,
        serialized_weight_edit_produced=False,arithmetic=work.result())
