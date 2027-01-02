"""Exact rounding and codec reference for the bounded D5 validation gate."""
from fractions import Fraction
import struct

D5, Q, BASE, NMAX = 7372800, 1 << 24, 1 << 23, 16384
BIAS, NODES, RECORD_WORDS = 400000, 960, 6
INPUT_BYTES, OUTPUT_BYTES, WORK_BYTES = 848, 144, 46144
IN_MAGIC = int.from_bytes(b'HD5RBR00', 'little')
OUT_MAGIC = int.from_bytes(b'HD5RBOUT', 'little')
HALF, ONE, FRAC = 0x3fe0000000000000, 0x3ff0000000000000, (1 << 52)-1
M = 3840
C = Fraction((1 << 38)+1, 1 << 38)

def need(ok, reason):
    if not ok:
        raise ValueError(reason)

def rounded_ratio(n, d):
    """Positive normal binary64, nearest-even, using integers only."""
    need(type(n) is int and type(d) is int and n > 0 and d > 0, 'positive ratio')
    e = n.bit_length() - d.bit_length()
    below = n < (d << e) if e >= 0 else (n << -e) < d
    if below:
        e -= 1
    shift = 52-e
    numerator, denominator = (n << shift, d) if shift >= 0 else (n, d << -shift)
    mantissa, remainder = divmod(numerator, denominator)
    if 2*remainder > denominator or (2*remainder == denominator and mantissa & 1):
        mantissa += 1
    if mantissa == 1 << 53:
        mantissa >>= 1
        e += 1
    need(1 <= e+1023 <= 2046 and 1 << 52 <= mantissa < 1 << 53, 'normal range')
    return ((e+1023) << 52) | (mantissa & FRAC)

def exact_value(bits):
    need(type(bits) is int and 0 < bits < 0x7ff0000000000000, 'positive finite bits')
    exponent = (bits >> 52)-1023-52
    need(bits >> 52 > 0, 'normal bits')
    mantissa = (bits & FRAC) | (1 << 52)
    return Fraction(mantissa << exponent, 1) if exponent >= 0 else Fraction(mantissa, 1 << -exponent)

def normalized(bits, exponent_shift=0):
    exponent = (bits >> 52)-1022+exponent_shift
    need(1 <= bits >> 52 <= 2046 and -BIAS <= exponent <= BIAS, 'scaled exponent range')
    return (bits & FRAC) | HALF, exponent+BIAS

THRESHOLD_MANTISSA = rounded_ratio(M*C.numerator, C.denominator*4096)
need(exact_value(THRESHOLD_MANTISSA)*4096 == M*C, 'threshold exactness')

def shrink(a):
    return (a+BASE+1)//2 if a < BASE else (a+BASE)//2

def boundary(center):
    need(type(center) is int and Q//4 <= center <= 3*Q//4, 'center Q24')
    return center+(1 if center<=BASE else -1)*(abs(BASE-center)//4)

def validate(rows, alternate, center, risk_boundary):
    need(type(rows) in (list, tuple) and len(rows) == 32, '32 support rows')
    need(type(alternate) is int and Q//4 <= alternate <= 3*Q//4, 'alternate Q24')
    need(type(center) is int and center == shrink(alternate), 'frozen midpoint toward baseline')
    need(type(risk_boundary) is int and risk_boundary == boundary(center), 'frozen quarter boundary toward baseline')
    for row in rows:
        need(type(row) in (list, tuple) and len(row) == 3, 'row shape')
        a,b,n = row
        need(all(type(x) is int for x in row) and 1 <= a <= D5 and 1 <= b <= D5
             and 0 <= n <= NMAX, 'row domain')
    need(sum(r[0] for r in rows) == sum(r[1] for r in rows) == D5, 'normalized component laws')
    need(any(a != b for a,b,_ in rows), 'identifiable component laws')
    total = sum(r[2] for r in rows)
    need(1 <= total <= NMAX, 'total validation episodes')
    return total

def encode_input(rows, alternate, center, risk_boundary):
    total = validate(rows, alternate, center, risk_boundary)
    words = [IN_MAGIC,2,D5,Q,alternate,center,risk_boundary,32,total,0]
    words.extend(x for row in rows for x in row)
    return struct.pack('<106Q', *words)

def decode_input(packet):
    need(type(packet) is bytes and len(packet) == INPUT_BYTES, 'complete source extent')
    words = struct.unpack('<106Q',packet)
    need(words[:4] == (IN_MAGIC,2,D5,Q) and words[7] == 32 and words[9] == 0, 'input header')
    rows = [tuple(words[i:i+3]) for i in range(10,106,3)]
    total = validate(rows,words[4],words[5],words[6])
    need(total == words[8], 'declared total')
    return rows,words[4],words[5],words[6]

def evaluate(rows, alternate, center, risk_boundary):
    """Return the entire output and trace; no sampling, fitting or adoption."""
    total = validate(rows,alternate,center,risk_boundary)
    trace = []
    divisions = multiplications = 0
    def append(kind,row,left,right,mantissa,exponent):
        need(len(trace) < NODES and HALF <= mantissa < ONE and 0 <= exponent <= 2*BIAS,
             'trace capacity and scaled value')
        trace.append((kind,row,left,right,mantissa,exponent))
        return len(trace)
    def multiply(left,right,row):
        nonlocal multiplications
        need(1 <= left <= len(trace) and 1 <= right <= len(trace), 'prior trace nodes')
        l,r = trace[left-1],trace[right-1]
        exact = exact_value(l[4])*exact_value(r[4])
        bits = rounded_ratio(exact.numerator,exact.denominator)
        m,e = normalized(bits,l[5]+r[5]-2*BIAS)
        multiplications += 1
        need(multiplications <= 927, 'multiplication budget')
        return append(2,row,left,right,m,e)
    def power(leaf,n,row):
        acc = 0
        while n:
            if n & 1:
                acc = leaf if acc == 0 else multiply(acc,leaf,row)
            n >>= 1
            if n:
                leaf = multiply(leaf,leaf,row)
        return acc
    final = 0
    if center != BASE:
        for row,(u,v,n) in enumerate(rows):
            if n == 0:
                continue
            na,nc = (Q-alternate)*u+alternate*v,(Q-risk_boundary)*u+risk_boundary*v
            m,e = normalized(rounded_ratio(na,nc))
            divisions += 1
            leaf = append(1,row,0,0,m,e)
            term = power(leaf,n,row)
            final = term if final == 0 else multiply(final,term,32)
        need(final > 0 and divisions <= 32, 'nonempty evaluation')
        mantissa,exponent = trace[final-1][4:]
        accepted = (exponent,mantissa) >= (BIAS+12,THRESHOLD_MANTISSA)
    else:
        mantissa,exponent,accepted = HALF,BIAS+1,False
    header = [len(trace),divisions,multiplications,final,total,int(center==BASE),0,0]
    work = header + [x for record in trace for x in record]
    work += [0]*(WORK_BYTES//8-len(work))
    output = [OUT_MAGIC,2,Q,total,alternate,center,risk_boundary,int(accepted),int(center==BASE),
              mantissa,exponent,divisions,multiplications,final,M,1<<38,0,0]
    return {'output':struct.pack('<18Q',*output),'work':struct.pack('<5768Q',*work),
            'trace':trace,'accepted':accepted,'no_update':center==BASE,
            'mantissa_bits':mantissa,'biased_exponent':exponent,
            'divisions':divisions,'multiplications':multiplications,'final_node':final}
