"""Integer-only wire codec and independent semantic admission for the new ABI."""
import struct
from dual_layout import *

def words(raw):
    if len(raw) % 8:
        raise ValueError("word extent")
    return list(struct.unpack("<"+"Q"*(len(raw)//8), raw))

def encode_words(values):
    if any(type(v) is not int or not 0 <= v <= U64_MAX for v in values):
        raise ValueError("unsigned 64-bit words")
    return struct.pack("<"+"Q"*len(values),*values)

def finite(w):
    return (w & EXP) != EXP

def nonnegative(w):
    return not (w & SIGN) or (w & MAG) == 0

def make_input(*, d, m, first, sweep, sweeps, v, x, lambdas, rows, bindings):
    n=len(rows)
    ilen,olen=extents(d,m,n)
    if len(v)!=d or len(x)!=d or len(lambdas)!=m:
        raise ValueError("complete v/x/lambda state")
    if any(len(row)!=d+1 for row in rows):
        raise ValueError("complete block A/b rows")
    if set(bindings)!=set(BINDING_ROLES):
        raise ValueError("all eight named bindings")
    digest_raw=[]
    for name in BINDING_ROLES:
        value=bindings[name]
        if type(value) is not str or len(value)!=64 or any(c not in "0123456789abcdef" for c in value):
            raise ValueError("lowercase SHA256 binding")
        digest_raw.append(bytes.fromhex(value))
    values=[MAGIC,VERSION,d,m,n,first,sweep,sweeps,sweep*m+first,ARITHMETIC_PROFILE,
            d+m,8*(d+1),ilen,olen,0,0]
    header=encode_words(values)+b"".join(digest_raw)
    payload=encode_words(list(v)+list(x)+list(lambdas)+[w for row in rows for w in row])
    assert len(header)==HEADER_BYTES and len(header+payload)==ilen
    return header+payload,header,olen

def preflight(raw, expected, output_bytes):
    """Return (status, decoded-or-None), in target refusal precedence."""
    if len(raw)<HEADER_BYTES or len(expected)!=HEADER_BYTES:
        return 2,None
    h=dict(zip(INPUT_FIELDS,words(raw[:128])))
    d,m,n=h["dimension"],h["total_rows"],h["block_rows"]
    first,sweep,K=h["first_row"],h["sweep_index"],h["sweep_count"]
    if (h["magic"]!=MAGIC or h["version"]!=VERSION or h["arithmetic_profile"]!=ARITHMETIC_PROFILE
        or h["reserved0"]!=0 or h["reserved1"]!=0 or d not in DIMENSIONS):
        return 1,None
    if not (1<=m<=MAX_ROWS and 1<=n<=MAX_BLOCK_ROWS and first<m and
            1<=K<=MAX_SWEEPS and sweep<K):
        return 2,None
    if first+n>m:
        return 2,None
    ilen,olen=extents(d,m,n)
    if (len(raw)!=ilen or output_bytes!=olen or h["input_bytes"]!=ilen or h["output_bytes"]!=olen
        or h["state_words"]!=d+m or h["row_bytes"]!=8*(d+1)):
        return 2,None
    if h["completed_before"]!=sweep*m+first:
        return 6,None
    if raw[:HEADER_BYTES]!=expected:
        return 3,None
    initial=(first==sweep==0)
    for i,name in enumerate(BINDING_ROLES):
        zero=(raw[128+32*i:160+32*i]==bytes(32))
        if zero != (initial and name=="preceding_output_sha256"):
            return 6,None
    payload=words(raw[HEADER_BYTES:])
    v=payload[:d];x=payload[d:2*d];lambdas=payload[2*d:2*d+m]
    row_words=payload[2*d+m:]
    rows=[row_words[i*(d+1):(i+1)*(d+1)] for i in range(n)]
    for vw,xw in zip(v,x):
        if not finite(vw) or not finite(xw):
            return 4,None
        if initial and vw!=xw:
            return 6,None
    for value in lambdas:
        if not finite(value) or not nonnegative(value):
            return 4,None
        if initial and value!=0:
            return 6,None
    for row in rows:
        nonzero=False;unit=False
        for a in row[:-1]:
            if (a&MAG)>ONE:
                return 5,None
            nonzero |= bool(a&MAG)
            unit |= (a&MAG)==ONE
        if not finite(row[-1]) or (nonzero and not unit):
            return 5,None
    return 0,{"header":h,"v":v,"x":x,"lambda":lambdas,"rows":rows}

def parse_output(raw):
    if len(raw)<OUT_HEADER_BYTES:
        raise ValueError("complete output header")
    h=dict(zip(OUTPUT_FIELDS,words(raw[:128])))
    d,m,n=h["dimension"],h["total_rows"],h["block_rows"]
    _,olen=extents(d,m,n)
    if len(raw)!=olen or h["magic"]!=OUT_MAGIC or h["version"]!=VERSION:
        raise ValueError("output exact layout")
    payload=words(raw[OUT_HEADER_BYTES:])
    traces=payload[2*d+m:]
    return {"header":h,"bindings_hex":raw[128:384].hex(),
            "x":payload[:d],"lambda":payload[d:d+m],"scratch":payload[d+m:2*d+m],
            "trace":[dict(zip(TRACE_FIELDS,traces[16*i:16*(i+1)])) for i in range(n)]}

