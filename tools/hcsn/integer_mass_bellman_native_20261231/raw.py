"""Strict ABI packing and returned-frame parsing; never invokes a native service."""
import hashlib
import json
import struct
from ..integer_mass_bellman_20261231.compiler import Compiled
from . import layout as L

def digest(raw):return hashlib.sha256(raw).hexdigest()
def integer(x,low,high):
    if type(x) is not int or not low<=x<=high:raise ValueError("exact bounded integer required")
    return x
def put32(b,p,x):struct.pack_into("<I",b,p,integer(x,0,2**32-1))
def put_unsigned(b,p,x,n):
    integer(x,0,2**(32*n)-1);b[p:p+4*n]=x.to_bytes(4*n,"little")
def put_signed(b,p,x,n):
    if type(x) is not int:raise ValueError("exact signed integer required")
    put32(b,p,int(x<0));put_unsigned(b,p+4,abs(x),n)
def read32(b,p):return struct.unpack_from("<I",b,p)[0]
def unsigned(b,p,n):return int.from_bytes(b[p:p+4*n],"little")
def signed(b,p):
    sign=read32(b,p);value=unsigned(b,p+4,L.SCORE_LIMBS)
    if sign>1 or (value==0 and sign):raise ValueError("noncanonical signed magnitude")
    return -value if sign else value

def pack_config(c):
    if type(c) is not Compiled:raise ValueError("admitted immutable CPU configuration required")
    data=bytearray(L.CONFIG_BYTES);data[:4]=L.CONFIG_MAGIC
    header=(2,2,3,L.D,4096,L.SCORE_LIMBS,L.MASS_LIMBS,c.p_q16,c.h_q16,L.CONFIG_BYTES,1,0,0,0,0)
    for i,x in enumerate(header,1):put32(data,4*i,x)
    for p,x,n in ((L.CONFIG_QW,c.q_w,32),(L.CONFIG_G,c.gamma_numerator,4),
        (L.CONFIG_QG,c.gamma_denominator,4),(L.CONFIG_C,c.observation_cost,32)):
        put_unsigned(data,p,x,n)
    for i,p in enumerate(L.CONFIG_CA):put_unsigned(data,p,c.action_cost[i],32)
    for i,p in enumerate(L.CONFIG_U):put_signed(data,p,c.utility[i//2][i%2],32)
    return bytes(data)

def pack_query(masses,first,depth,prune=False):
    if type(masses) not in (list,tuple) or len(masses)!=2:raise ValueError("two masses required")
    if type(first) is not bool or type(prune) is not bool:raise ValueError("explicit Boolean phase/prune required")
    integer(depth,0,3);data=bytearray(L.QUERY_BYTES);data[:4]=L.QUERY_MAGIC
    for p,x in ((4,int(first)),(8,depth),(12,int(prune))):put32(data,p,x)
    for i,x in enumerate(masses):put_unsigned(data,16+512*i,x,128)
    return bytes(data)

def pack_output(fill=0):
    integer(fill,0,255);data=bytearray([fill])*L.OUTPUT_BYTES;data[:4]=L.OUTPUT_MAGIC
    for p,x in ((4,1),(8,L.SCORE_LIMBS),(12,L.MASS_LIMBS)):put32(data,p,x)
    return bytes(data)

def parse_output(data):
    if type(data) is not bytes or len(data)!=L.OUTPUT_BYTES:raise ValueError("exact output extent required")
    if (data[:4]!=L.OUTPUT_MAGIC or read32(data,4)!=1 or read32(data,8)!=L.SCORE_LIMBS
        or read32(data,12)!=L.MASS_LIMBS or read32(data,L.OUT_COMMIT)!=1 or read32(data,L.OUT_OVERFLOW)!=0):
        raise ValueError("complete successful integer output required")
    depth,first,prune=(read32(data,p) for p in (L.OUT_HORIZON,L.OUT_FIRST,L.OUT_PRUNE))
    if depth>3 or first>1 or prune>1:raise ValueError("invalid returned query")
    nodes=[]
    for i in range(L.MAX_NODES):
        p=L.NODE_BASE+i*L.FRAME_BYTES;visited=read32(data,p+L.FRAME_VISITED)
        if visited==0:
            if any(data[p:p+L.FRAME_BYTES]):raise ValueError("unvisited frame is not zero")
            continue
        if visited!=1:raise ValueError("invalid frame marker")
        row=dict(index=i,first=read32(data,p+L.FRAME_FIRST),depth=read32(data,p+L.FRAME_DEPTH),
            reason=read32(data,p+L.FRAME_REASON),action=read32(data,p+L.FRAME_ACTION),
            rank=read32(data,p+L.FRAME_RANK),children=[read32(data,p+j) for j in L.FRAME_CHILDREN],
            masses=[unsigned(data,p+j,L.MASS_LIMBS) for j in L.FRAME_MASS],
            total=unsigned(data,p+L.FRAME_TOTAL,L.MASS_LIMBS),
            scaled_value=signed(data,p+L.FRAME_SCORE),best_terminal=signed(data,p+L.FRAME_BEST),
            observation=signed(data,p+L.FRAME_OBSERVED),observation_upper=signed(data,p+L.FRAME_UPPER),
            scale=unsigned(data,p+L.FRAME_SCALE,L.SCORE_LIMBS))
        expected_depth=depth-((i+1).bit_length()-1)
        if (expected_depth<0 or row["depth"]!=expected_depth or row["first"]!=(first if i==0 else 0)
            or row["reason"] not in L.REASONS or row["action"]>2 or row["rank"]>=L.ROWS[row["depth"]]
            or row["total"]!=sum(row["masses"]) or row["scale"]<1):
            raise ValueError("invalid frame structure")
        reason=row["reason"]
        if ((reason==1 and (row["total"]!=0 or row["action"]!=0))
            or (reason==2 and row["depth"]!=0)
            or (reason>=3 and row["depth"]==0)
            or (reason==3 and (not prune or row["action"]==2))
            or (reason in (5,7) and row["action"]==2)
            or (reason in (4,6) and row["action"]!=2)):
            raise ValueError("reason conflicts with returned frame or query fields")
        if row["action"]<2:
            if row["rank"]!=row["action"] or row["children"]!=[0xffffffff]*2:raise ValueError("terminal rank differs")
            row["children"]=None
        else:
            if row["depth"]==0:raise ValueError("observation at horizon zero")
            r=L.ROWS[row["depth"]-1]
            if any(c>=r for c in row["children"]) or row["rank"]!=2+row["children"][0]*r+row["children"][1]:
                raise ValueError("original child ranking differs")
        nodes.append(row)
    by_index={r["index"]:r for r in nodes}
    if 0 not in by_index:raise ValueError("root missing")
    for i,row in by_index.items():
        children=(2*i+1,2*i+2);expanded=row["reason"] in (6,7)
        if any((c in by_index)!=expanded for c in children):raise ValueError("visited child frontier differs")
        if i and (i-1)//2 not in by_index:raise ValueError("orphan frame")
        if row["reason"]==6 and row["children"]!=[by_index[c]["rank"] for c in children]:raise ValueError("selected child ranks differ")
        if row["reason"]==4 and row["children"]!=[0,0]:raise ValueError("zero-discount children differ")
    counters=dict(nodes=read32(data,L.OUT_NODES),massKernelCalls=read32(data,L.OUT_KERNELS),
        upperBoundStops=read32(data,L.OUT_UPPER_STOPS),zeroMassReturns=read32(data,L.OUT_ZERO_MASS),
        zeroDiscountShortcuts=read32(data,L.OUT_ZERO_GAMMA))
    wanted=dict(nodes=len(nodes),massKernelCalls=2*sum(r["reason"] in (6,7) for r in nodes),
        upperBoundStops=sum(r["reason"]==3 for r in nodes),zeroMassReturns=sum(r["reason"]==1 for r in nodes),
        zeroDiscountShortcuts=sum(r["reason"] in (4,5) for r in nodes))
    if counters!=wanted:raise ValueError("counter accounting differs from returned frames")
    children=[read32(data,p) for p in L.OUT_CHILDREN]
    if children==[0xffffffff]*2:children=None
    answer=dict(scaled_value=signed(data,L.OUT_SCORE),value_denominator=unsigned(data,L.OUT_DENOMINATOR,L.SCORE_LIMBS),
        action=read32(data,L.OUT_ACTION),rank=read32(data,L.OUT_RANK),children=children)
    if answer["value_denominator"]<1 or any(answer[k]!=by_index[0][k] for k in ("scaled_value","action","rank","children")):
        raise ValueError("committed root differs")
    return dict(answer=answer,counters=counters,nodes=nodes,first=bool(first),depth=depth,prune=bool(prune))

def manifest(compiled):
    raw=pack_config(compiled)
    return dict(schema="hepta.integer-mass-bellman-native-config.v1",
        compiled_model_identity=compiled.identity,compiled_document_sha256=digest(compiled.dumps()),
        native_config_sha256=digest(raw),native_config_bytes=len(raw),complete_authored_fields=json.loads(compiled.dumps()),
        native_execution_qualified=False,native_calls=0,
        semantics="exact unquantized finite Bellman; not stored F32 alpha equivalence")
