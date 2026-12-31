"""Exact unit-weight F64-dyadic host interface to a separately admitted HIA image.

Only odd significands of at most 53 bits with a coupled shift through bit 123
are admitted. This is a strict subset of the former general 124-bit interface.
No compiler, native image, model, or Gram evaluation executes on import.
"""
import hashlib
import struct
import types
from pathlib import Path

REFERENCE_SHA256="662358537b995adbb0ccb96984d29765c39be632e09ad859bae2614ef91ca063"
_reference_path=Path(__file__).with_name("bigint_reference.py")
_reference_raw=_reference_path.read_bytes()
if hashlib.sha256(_reference_raw).hexdigest()!=REFERENCE_SHA256:
    raise ValueError("frozen strong bigint reference identity")
_REF=types.ModuleType("_frozen_trigram_bigint_reference")
_REF.__file__=str(_reference_path)
exec(compile(_reference_raw,str(_reference_path),"exec"),_REF.__dict__)
# Keep original bodies AND original globals/validation. The baseline is not
# charged the new packed odd53 admission work.
direct_unit_rowwise=_REF.direct_unit_rowwise
direct_unit_columnsum=_REF.direct_unit_columnsum
encode_wide_record=_REF.encode_wide_record

MAX_M=32
MAX_K=33
MAX_SOURCE=1<<124
MANTISSA_MASK=(1<<53)-1
RADIX=1<<31
U64=(1<<64)-1
SLOTS=561
CANONICAL_WORDS=5610
WORKSPACE_BYTES=46656
MAX_INPUT_BYTES=8464
DENOMINATOR_EXPONENT=248
SYMBOL="pft_unit_f64_gram9"
INPUT_SCHEMA="pft.unit-f64-gram9.packed-odd53-shift124.v1"
NATIVE_OUTPUT_SCHEMA="pft.signed-gram.radix31-nine-unit124.v1"

def encode_rows(rows):
    rows=_REF.validate_rows(rows)
    m=len(rows);k=len(rows[0]);words=[m,k]
    for row in rows:
        for value in row:
            if value==0:
                words.append(0)
                continue
            magnitude=abs(value)
            shift=(magnitude&-magnitude).bit_length()-1
            odd=magnitude>>shift
            if not (0<odd<=MANTISSA_MASK and odd&1 and 0<=shift<=123
                    and odd.bit_length()+shift<=124):
                raise ValueError("source outside strict odd53 coupled-shift domain")
            word=odd|(shift<<53)|((value<0)<<60)
            if word>>61:
                raise ArithmeticError("packed reserved bits")
            words.append(word)
    payload=struct.pack("<"+"Q"*len(words),*words)
    if len(payload)!=8*(2+m*k) or len(payload)>MAX_INPUT_BYTES:
        raise ArithmeticError("packed source length")
    return payload

def decode_workspace(workspace,m,k):
    if type(workspace) is not bytes or len(workspace)!=WORKSPACE_BYTES:
        raise ValueError("exact nine-limb workspace bytes required")
    if type(m) is not int or type(k) is not int or not 1<=m<=MAX_M or not 1<=k<=MAX_K:
        raise ValueError("decoder dimensions")
    words=struct.unpack_from("<5610Q",workspace,0)
    signs=words[:SLOTS];limbs=words[SLOTS:];used=k*(k+1)//2
    if any(sign not in (0,1,U64) for sign in signs) or any(d>=RADIX for d in limbs):
        raise ValueError("noncanonical nine-limb native output")
    if any(signs[used:]) or any(limbs[9*used:]):
        raise ValueError("unused canonical output slots nonzero")
    bound=m*(MAX_SOURCE-1)**2;values=[]
    for index in range(SLOTS):
        part=limbs[9*index:9*index+9]
        if part[8]>=32:
            raise ValueError("unit 32-row signed-prefix top-limb bound")
        if (signs[index]==0)!=(not any(part)):
            raise ValueError("noncanonical signed zero")
        magnitude=sum(d<<(31*j) for j,d in enumerate(part))
        sign=-1 if signs[index]==U64 else signs[index]
        if index<used:
            value=sign*magnitude
            if abs(value)>bound:
                raise ValueError("native unit Gram source-domain bound")
            values.append(value)
    index=0
    for j in range(k):
        if values[index]<0:
            raise ValueError("native unit Gram negative diagonal")
        index+=k-j
    return tuple(values)

def native_unit_gram(rows,invoke):
    """invoke owns the admitted sole export and returns packed u64 plus bytes.

    Packed status high32 is the ABI status and low32 is Core u32. Internal
    helpers have producer preconditions and are never consumer entry points.
    Scratch is excluded from value comparison, not from allocation guards.
    """
    payload=encode_rows(rows)
    m,k=struct.unpack_from("<QQ",payload)
    packed,workspace=invoke(payload)
    if type(packed) is not int or not 0<=packed<=U64 or packed>>32 or packed&0xffffffff:
        raise RuntimeError("nonzero packed ABI/Core status")
    return decode_workspace(workspace,m,k)
