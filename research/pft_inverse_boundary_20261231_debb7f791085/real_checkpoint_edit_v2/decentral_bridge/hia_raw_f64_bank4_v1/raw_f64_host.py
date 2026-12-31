"""New raw binary64 ABI host source; no native, model or Gram runs on import."""
import hashlib,math,struct,types
from pathlib import Path
BRIDGE_SHA="eda5267ebc339a95b04a8b7b8e54441b7d98f7424169d2b7fc59522e4a2ee7a0"
_path=Path(__file__).with_name("bridge_f64_unit_gram9.py");_raw=_path.read_bytes()
if hashlib.sha256(_raw).hexdigest()!=BRIDGE_SHA:raise ValueError("frozen bridge identity")
_REF=types.ModuleType("_original_unit9_bridge");_REF.__file__=str(_path)
exec(compile(_raw,str(_path),"exec",dont_inherit=True),_REF.__dict__)
MAX_M=32
MAX_K=33
MAX_INPUT_BYTES=8464
SOURCE_EXPONENT=124
DENOMINATOR_EXPONENT=248
WORKSPACE_BYTES=46656
NEW_SYMBOL="pft_unit_f64_bytes_gram9"
INPUT_SCHEMA="pft.original-binary64-le-unit-Gram-source124.v1"
U64=(1<<64)-1
def raw_header(raw):
 if type(raw) is not bytes or not 16<=len(raw)<=MAX_INPUT_BYTES:raise ValueError("immutable bounded bytes")
 m,k=struct.unpack_from("<QQ",raw)
 if not 1<=m<=MAX_M or not 1<=k<=MAX_K or len(raw)!=16+8*m*k:raise ValueError("dimensions or exact length")
 return m,k
def exact_word_lift(word):
 """Independent bit-domain oracle, not the performance baseline decoder."""
 if type(word) is not int or not 0<=word<=U64:raise ValueError("exact u64")
 sign=word>>63;exponent=(word>>52)&2047;fraction=word&((1<<52)-1)
 if exponent==0 and fraction==0:return 0
 if not 899<=exponent<=1022:raise ValueError("source exponent/domain")
 significand=(1<<52)|fraction
 if exponent<951:
  distance=951-exponent
  if significand&((1<<distance)-1):raise ValueError("not on 2^-124 grid")
  value=significand>>distance
 else:value=significand<<(exponent-951)
 if not 0<value<1<<124:raise ArithmeticError("lifted bound")
 return -value if sign else value
def exact_word_odd_shift(word):
 value=exact_word_lift(word)
 if value==0:return (0,0,0)
 mag=abs(value);shift=(mag&-mag).bit_length()-1;odd=mag>>shift
 if not (odd&1 and odd.bit_length()<=53 and 0<=shift<=123 and odd.bit_length()+shift<=124):raise ArithmeticError("domain equivalence")
 return (-1 if value<0 else 1,odd,shift)
def oracle_rows_from_raw(raw):
 m,k=raw_header(raw);values=[exact_word_lift(w) for (w,) in struct.iter_unpack("<Q",raw[16:])]
 return tuple(tuple(values[r*k:(r+1)*k]) for r in range(m))

def fast_python_rows_from_raw(raw):
 """C unpack/ldexp/int ingress; all costs remain inside the Python path.
 Scaling |x|<1 by 2^124 is exact in binary64 without overflow/underflow.
 """
 m,k=raw_header(raw);floats=struct.unpack_from("<"+str(m*k)+"d",raw,16);values=[]
 for value in floats:
  if not math.isfinite(value) or not abs(value)<1:raise ValueError("finite |x|<1")
  lifted=math.ldexp(value,124)
  if not lifted.is_integer():raise ValueError("not on 2^-124 grid")
  values.append(int(lifted))
 return tuple(tuple(values[r*k:(r+1)*k]) for r in range(m))
def python_rowwise_from_raw(raw):return _REF.direct_unit_rowwise(fast_python_rows_from_raw(raw))
def python_columnsum_from_raw(raw):return _REF.direct_unit_columnsum(fast_python_rows_from_raw(raw))
def native_from_raw(raw,invoke):
 """invoke must bind the new sole symbol and an independently admitted image."""
 m,k=raw_header(raw);packed,workspace=invoke(raw)
 if type(packed) is not int or not 0<=packed<=U64 or packed>>32 or packed&0xffffffff:raise RuntimeError("new ABI/Core status")
 return _REF.decode_workspace(workspace,m,k)
encode_wide_record=_REF.encode_wide_record

# Frozen canonical decoder and synthetic-only original oracle; no altered globals.
decode_workspace=_REF.decode_workspace
reference_gram_rowwise=_REF.direct_unit_rowwise
NATIVE_OUTPUT_SCHEMA=_REF.NATIVE_OUTPUT_SCHEMA
