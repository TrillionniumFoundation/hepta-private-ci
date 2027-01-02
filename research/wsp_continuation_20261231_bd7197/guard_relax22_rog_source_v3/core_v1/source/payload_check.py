"""Derived independent physical check of exactly the frozen retained357/379 rows."""
from fractions import Fraction as Q
import hashlib
import io
import struct
import zipfile
import stat
from . import rational as A
from . import support as S

def decode_word(word,a):
    a.mark("physical_F32_decode_attempted")
    S.need(type(word) is int and 0<=word<2**32,"PHYSICAL_U32")
    exponent=(word>>23)&255;fraction=word&0x7fffff
    S.need(exponent!=255,"FINITE_PHYSICAL_F32")
    sign=-1 if (word>>31) else 1
    if exponent==0:
        value=Q(sign*fraction,1<<149)
    else:
        integer=sign*((1<<23)+fraction);shift=exponent-150
        value=Q(integer*(1<<shift)) if shift>=0 else Q(integer,1<<(-shift))
    a.check(value);a.mark("physical_F32_decode_completed");return value

def words_and_values(raw,a):
    S.need(type(raw) is bytes and len(raw)==384,"EXACT_384_BYTES")
    words=tuple(int.from_bytes(raw[4*i:4*i+4],"little") for i in range(96))
    return words,tuple(decode_word(w,a) for w in words)

def check_original(data,a):
    words,values=words_and_values(data["current"],a)
    parent_words,parent=words_and_values(data["parent"],a)
    S.need(all(values[j]==-values[48+j] and parent[j]==-parent[48+j] for j in range(48)),
           "ORIGINAL_CENTERED_FIELDS")
    S.need(all(parent[j]==0 for j in tuple(range(24,48))+tuple(range(72,96))),
           "ORIGINAL_ZERO_POSTERIOR_PARENT")
    old48=tuple(words[48*r+j] for r in range(2) for j in range(24))
    S.need(old48==data["old48_words"],"SAVED_OLD48_BIT_IDENTITY")
    half=tuple(words[72+2*h]&0x7fffffff for h in range(12))
    S.need(all(0<=w<=0x7f7fffff for w in half),"ORIGINAL_FINITE_HALF_MAGNITUDE_WORDS")
    half_values=tuple(values[72+2*h] for h in range(12))
    for h,t in enumerate(half_values):
        a.due()
        S.need(t>=0 and values[24+2*h]==-t and values[25+2*h]==t and values[73+2*h]==-t,
               "ORIGINAL_FOUR_WORD_EFFECTIVE_TEMPLATE")
        S.need(a.mul(Q(2),t)==data["anchor"][h],"SAVED_ANCHOR_EQUALS_PHYSICAL")
    return {"words":words,"half_words":half,"half_values":half_values}

def materialize(current,original_half,selected):
    S.need(type(selected) is tuple and len(selected)==12 and
           all(type(w) is int and 0<=w<=0x7f7fffff for w in selected),"SELECTED_HALF_WORDS")
    words=list(struct.unpack("<96I",current))
    for h,w in enumerate(selected):
        if w!=original_half[h]:
            words[24+2*h]=w|0x80000000;words[25+2*h]=w
            words[72+2*h]=w;words[73+2*h]=w|0x80000000
    return struct.pack("<96I",*words)

def independent_payload(data,state,selected,raw,a):
    a.mark("independent_payload_attempted")
    words,values=words_and_values(raw,a)
    S.need(raw[:96]==data["current"][:96] and raw[192:288]==data["current"][192:288],
           "OLD48_BYTES_UNCHANGED")
    S.need(all(values[j]==-values[48+j] for j in range(48)),"FINAL_CENTERED_FIELD")
    effective=[];allowed=set()
    for h,w in enumerate(selected):
        offsets=(24+2*h,25+2*h,72+2*h,73+2*h)
        t=values[72+2*h]
        S.need((words[72+2*h]&0x7fffffff)==w and t>=0 and
               tuple(values[j] for j in offsets)==(-t,t,t,-t),"FINAL_FOUR_WORD_TEMPLATE")
        if w==state["half_words"][h]:
            S.need(all(words[j]==state["words"][j] for j in offsets),"UNCHANGED_ZERO_SIGNS_PRESERVED")
        else:
            S.need(tuple(words[j] for j in offsets)==(w|0x80000000,w,w,w|0x80000000),
                   "CHANGED_COORDINATE_CANONICAL_BITS")
            allowed.update(offsets)
        effective.append(a.mul(Q(2),t))
    changed=[i for i,(x,y) in enumerate(zip(words,state["words"])) if x!=y]
    S.need(set(changed)<=allowed,"ONLY_ALLOWED_POSTERIOR_WORDS")
    if selected==state["half_words"]:S.need(raw==data["current"],"NO_EDIT_FULL_BYTES")
    rows=[]
    for row in data["rows"]:
        value=a.independent_row(row,tuple(effective))
        a.mark("slack_sign_tests_completed")
        rows.append({"name":row[0],"slack":A.qwire(value),"nonnegative":value>=0})
    S.need(len(rows) in (357,379) and all(x["nonnegative"] for x in rows),"FINAL_ALL_RETAINED_PASSED")
    a.mark("independent_payload_completed")
    return {"schema":"hepta.guard-relax22.physical-check.v1",
            "payload_bytes":len(raw),"payload_sha256":S.sha(raw),
            "physical_changed_word_indices":changed,"physical_changed_words":len(changed),
            "changed_half_words":sum(x!=y for x,y in zip(selected,state["half_words"])),
            "old48_words_bit_equal":True,"all_retained_rows_pass":True,"retained_count":len(rows),"rows":rows,
            "actual_F64_consumer_checked":False,"quality_or_NDU_improvement_claimed":False}

def npy_bytes(payload):
    S.need(type(payload) is bytes and len(payload)==384,"PAYLOAD_FOR_NPY")
    text="{'descr': '<f4', 'fortran_order': False, 'shape': (2, 48), }"
    pad=(-((10+len(text)+1)%16))%16
    header=(text+" "*pad+"\n").encode("ascii")
    return b"\x93NUMPY\x01\x00"+struct.pack("<H",len(header))+header+payload

def npz_bytes(npy,member):
    S.relative(member);S.need("/" not in member and member.endswith(".npy"),"NPZ_MEMBER")
    output=io.BytesIO()
    info=zipfile.ZipInfo(member,date_time=(1980,1,1,0,0,0))
    info.create_system=3;info.external_attr=(stat.S_IFREG|0o600)<<16
    info.compress_type=zipfile.ZIP_STORED
    with zipfile.ZipFile(output,"w",compression=zipfile.ZIP_STORED) as z:z.writestr(info,npy)
    return output.getvalue()

