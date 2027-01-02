"""Closed F32-lifted 2x128xN HIA GEMM using admitted R50 scalar SSE2 bodies.

Core v9 retains all loops, byte memory guards and value-domain checks. Only the
two exact scalar functions receive an internal-ABI adapter. No external BLAS.
"""
from hashlib import sha256
from pathlib import Path
import json,struct,tempfile
PROFILE="hepta.hia.program.direct-linux-x86_64-f32lifted-gemm2x128-sse2.v1"
SELECTION="r50-gemm2x128-f32lifted-rne-v1"
REFERENCE_SHA256="71f82df339460e081d661d4cd6486bff3de66fce1c528f45adc3e54b3fb164e6"
CORE_SCHEMA="hepta.hia.program.v9"
BUFFER_EXPORTS=(("r17_gemm2x128",1<<20),)
PRIVATE={name:"__r17_binary64_"+name+"_sse2"for name in ("add64","mul64")}
ADAPTER_PREFIX=bytes.fromhex("554889e54881ec100000004c8b9c24000000004889b5f8ffffff488b8700000000488bb7080000004889c7")
ADAPTER_SUFFIX=bytes.fromhex("4c8b95f8ffffff49898200000000c9c3")
RUNTIME_ASSUMPTIONS=[
 "Linux x86-64 LP64 SysV ABI and SSE2 on every available CPU",
 "ordinary Core lowering owns all loops, checked integer/address operations and borrowed-byte guards",
 "Core internal adapters read two words from the generated live input slots and write one word to the generated result slot",
 "each hardware leaf saves/restores full MXCSR and executes one nonfused RNE ADDSD or MULSD with gradual underflow",
 "the exact Core rejects operands outside finite binary32 values lifted exactly to binary64 before output writes",
 "GEMM uses K=128, two hidden rows, 1<=N<=512 and unchanged k order; result nonfinite still rejects",
 "abort is the only nonlocal Core import; linker, loader, libc abort and hardware semantics are trusted",
 "callers supply live disjoint mutable buffers; numeric range checks cannot authenticate pointer allocation provenance",
 "finite source specialization and measured qualification are not universal machine-checked refinement"
]
def need(ok,message):
 if not ok:
  from .hia_program_native import HIAProgramNativeRejected
  raise HIAProgramNativeRejected("E_HIA_BINARY64_GEMM: "+message)
def reference_program():
 from .hia_agent_assembly import assemble_program
 p=Path(__file__).with_name("hia_binary64_gemm2x128_reference.hepta");raw=p.read_bytes()
 need(sha256(raw).hexdigest()==REFERENCE_SHA256,"reference bytes changed")
 return assemble_program(raw.decode("ascii"),source_name=p.name)
def classify(program):
 from .hia_program import VerifiedProgram,verify_program
 need(type(program)is VerifiedProgram,"immutable verified Core required")
 checked=verify_program(program)
 need(checked.canonical_bytes==program.canonical_bytes and checked.input_sha256==program.input_sha256,"Core identity changed")
 reference=reference_program()
 need(checked.canonical_bytes==reference.canonical_bytes,"complete F32-lifted GEMM graph differs")
 need(checked.as_dict()["schema"]==CORE_SCHEMA,"explicit Core v9 required")
 return checked
def require_host():
 from .hia_scan_simd import require_host as check
 check("sse2")
def implementation_hash(base,selection):
 need(type(selection)is str and selection==SELECTION,"explicit closed selection")
 require_host();digest=sha256((base+"\0"+PROFILE+"\0"+selection).encode())
 for name in ["hia_binary64_gemm.py","hia_binary64_gemm2x128_reference.hepta","hia_binary64_sse2.py","hia_binary64_sse2_encoding.py","hia_scan_simd.py","hia_scan_shape.py"]:
  digest.update(b"\0"+name.encode()+b"\0"+Path(__file__).with_name(name).read_bytes())
 return digest.hexdigest()
def _symbols(data):
 need(type(data)is bytes and 64<=len(data)<=64<<20,"bounded ELF")
 h=struct.unpack_from("<16sHHIQQQIHHHHHH",data)
 need(h[0][:7]==b"\x7fELF\x02\x01\x01"and h[1]in(1,3)and h[2]==62,"ELF64 x86-64")
 shoff,shsize,shnum=h[6],h[11],h[12]
 need(shsize==64 and 1<=shnum<=256 and shoff+shsize*shnum<=len(data),"section bounds")
 sections=[struct.unpack_from("<IIQQQQIIQQ",data,shoff+64*i)for i in range(shnum)]
 tables=[s for s in sections if s[1]==2];need(len(tables)==1,"one complete static symbol table")
 table=tables[0];at,length,link,stride=table[4],table[5],table[6],table[9]
 need(0<=link<shnum and sections[link][1]==3 and stride==24 and length%24==0 and length<=24*4096 and at+length<=len(data),"symbol bounds")
 st=sections[link];need(st[4]+st[5]<=len(data),"string bounds");strings=data[st[4]:st[4]+st[5]];result={}
 for where in range(at+24,at+length,24):
  off,info,visibility,index,value,size=struct.unpack_from("<IBBHQQ",data,where)
  if not off:continue
  end=strings.find(b"\0",off);need(0<=off<end,"symbol name bounds")
  name=strings[off:end].decode("ascii")
  if index==0 or info&15!=2:continue
  need(index<shnum,"function section");section=sections[index];start=value-section[3]
  need(section[2]&4 and 0<=start and start+size<=section[5] and section[4]+start+size<=len(data),"function extent")
  need(name not in result,"unique function symbol")
  result[name]={"body":data[section[4]+start:section[4]+start+size],"value":value,"info":info,"visibility":visibility}
 return h[1],result
def inspect_image(data,image,program,selection,kind):
 from .hia_binary64_sse2 import verify_body
 require_host();checked=classify(program)
 need(selection==SELECTION and image.profile==PROFILE and image.core_sha256==checked.sha256 and image.foreign_buffer_exports==BUFFER_EXPORTS,"profile/Core/borrow binding")
 typ,symbols=_symbols(data);need(typ==({"object":1,"shared":3}.get(kind)),"artifact kind")
 if kind=="object":need(data==image.object_bytes,"complete object identity")
 functions=checked.as_dict()["functions"];indices={f["name"]:i for i,f in enumerate(functions)};rows=[]
 for name in ("add64","mul64"):
  helper=symbols.get(PRIVATE[name]);adapter=symbols.get("__hia_native_fn_"+str(indices[name]))
  need(helper is not None and adapter is not None,"closed private helper and adapter")
  need(helper["info"]==adapter["info"]==2 and helper["visibility"]==adapter["visibility"]==2,"internal functions remain local")
  verify_body(helper["body"],name)
  displacement=0 if kind=="object"else helper["value"]-(adapter["value"]+len(ADAPTER_PREFIX)+5)
  need(-(1<<31)<=displacement<1<<31,"adapter rel32 range")
  expected=ADAPTER_PREFIX+b"\xe8"+struct.pack("<i",displacement)+ADAPTER_SUFFIX
  need(adapter["body"]==expected,"complete internal ABI adapter differs")
  rows.append({"operation":name,"hardware_body_bytes":len(helper["body"]),"hardware_body_sha256":sha256(helper["body"]).hexdigest(),"adapter_bytes":len(adapter["body"]),"adapter_sha256":sha256(adapter["body"]).hexdigest(),"input_slot_bytes":16,"result_slot_bytes":8})
 return {"selection":selection,"isa":"sse2","geometry":{"rows":2,"k":128,"n_min":1,"n_max":512},"operand_domain":"exact finite binary32 lifted to binary64, enforced by Core bit checks","operations":rows,"k_order":"0..127 sequential; separate mul then add","max_borrowed_extent":1<<20,"adapter_local_stack_bytes":16,"leaf_local_stack_bytes":16,"universal_refinement_proved":False,"old_client14_binary_replaced":False}
def emit_checked(program,exports,selection,plan,scan_simd):
 from .hia_machine_x64 import native_implementation_identity
 from .hia_core_emitter_selection import active_core_emitter
 from .hia_core_lowering_selection import active_core_lowering
 from .hia_byte_wrapper_selection import active_byte_wrapper
 from .hia_program_native import _Emitter,_prologue,_implementation_hash,_inspect_object,HIAProgramMachine,TARGET,MAX_ARTIFACT_BYTES
 from .hia_native_byte_abi import normalize_exports
 from .hia_binary64_sse2 import verify_body
 from .hia_binary64_sse2_encoding import encode
 need(selection==SELECTION and type(selection)is str,"explicit closed selection")
 need(plan is None and scan_simd is None,"no mixed machine plan or scan")
 need(type(exports)is tuple and exports==BUFFER_EXPORTS,"exact explicit borrowed-byte manifest")
 need(not native_implementation_identity()and active_core_emitter()is None and active_core_lowering()is None and active_byte_wrapper()is None,"no incompatible selected native owner")
 before=implementation_hash(_implementation_hash(),selection);checked=classify(program)
 normalized=normalize_exports(exports,checked);need(normalized==BUFFER_EXPORTS,"borrow manifest normalization")
 class GemmEmitter(_Emitter):
  def render(self):
   for name in ("add64","mul64"):
    body=encode(name);verify_body(body,name);self.c.align(64);start=len(self.c.data);self.c.emit(body)
    self.symbols.append({"name":PRIVATE[name],"offset":start,"size":len(body),"global":False})
   return super().render()
  def emit_function(self,fn):
   name=fn["name"]
   if name not in PRIVATE:return super().emit_function(fn)
   need([p["type"]for p in fn["params"]]==["u64","u64"]and fn["returns"]==["u64"],"adapter exact signature")
   c=self.c;begin=len(c.data);_prologue(c,16);c.store("rbp",-8,"rsi");c.load("rax","rdi",0);c.load("rsi","rdi",8);c.mov_rr("rdi","rax")
   c.call(PRIVATE[name]);c.load("r10","rbp",-8);c.store("r10",0,"rax");c.leave();c.ret()
   self.symbols.append({"name":self.function_symbol(name),"offset":begin,"size":len(c.data)-begin,"global":False});self.frames.append((name,16))
 emitter=GemmEmitter(checked.as_dict(),checked.scalar_entrypoints,foreign_buffer_exports=normalized)
 text,obj=emitter.render();need(len(obj)<=MAX_ARTIFACT_BYTES,"object budget")
 exported=tuple(sorted(emitter.exports));inventory=_inspect_object(obj,exported);need(inventory["undefined"]==["abort"],"only original Core abort import")
 image=HIAProgramMachine(obj,text,sha256(obj).hexdigest(),checked.sha256,before,exported,PROFILE,TARGET,checked.input_sha256,tuple(emitter.frames),None,normalized)
 inspect_image(obj,image,checked,selection,"object")
 need(before==implementation_hash(_implementation_hash(),selection),"implementation changed during emission")
 return image
def verify_gemm_library(program,*,library,receipt,binary64_sse2):
 from .hia_program_native import _read_artifact,emit_program_machine,compile_program_machine
 need(type(receipt)is dict and type(receipt.get("output"))is str,"build receipt")
 path=Path(library);supplied=_read_artifact(path)
 image=emit_program_machine(program,binary64_sse2=binary64_sse2,foreign_buffer_exports=BUFFER_EXPORTS)
 with tempfile.TemporaryDirectory(prefix="hia-gemm-verify-")as directory:
  rebuilt=Path(directory)/"program.so"
  actual=compile_program_machine(image,program=program,output=rebuilt,kind="shared",linker="ld",binary64_sse2=binary64_sse2)
  expected=_read_artifact(rebuilt)
 actual["output"]=receipt["output"]
 need(json.dumps(actual,sort_keys=True,allow_nan=False)==json.dumps(receipt,sort_keys=True,allow_nan=False),"receipt differs from independent recomputation")
 need(expected==supplied==_read_artifact(path),"complete installed bytes differ")
 inspect_image(supplied,image,program,binary64_sse2,"shared")
 actual["output"]=str(path.absolute());return actual
