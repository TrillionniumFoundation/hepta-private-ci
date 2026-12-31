"""Prepared-only pinned affine postprocessor. No solver/model/NPZ/native calls.
One external invocation; all returned outputs remain uninstalled candidate data.
"""
import base64
import encodings.cp437
import hashlib
import io
import json
import math
import os
import re
import resource
import signal
import stat
import sys
import time
import types
import zipfile
from fractions import Fraction

ARCHIVE = (2765970, "efad138bcaa85e86a703eaec5d858499de1b45a1a421741af83ee2e5f248f6aa")
PINS = {
 "actual/AFFINE_WITNESS.private.json": (2562091, "d58660df9544790958aafae744da78c4a8e205c7f91305646e53491696b1a51f"),
 "prepared/AFFINE_INPUT_V1.json": (86463, "1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316"),
 "actual/AFFINE_SUMMARY.json": (29795, "4d3f04e0dd466ede25c686313f518efcd30bc02f4ec05a3a5eb389afe4f28df6")}
CAPSULE = (42008, "77123e39b9c719feade371e0182c0c6e18ced7ede7f1312236c71673b7aeb8d8")
RNE_PIN = (2541, "59b22bce2744b4e17376f6d386b70095cebb007fe566d32772ce858282b2c456")
SOURCES = ("affine_contract.py", "affine_linear.py", "affine_lift.py",
 "wire_process_cleanup_v2.py", "affine_actual_spec.py", "affine_actual_inputs.py", "affine_actual_run.py")
ROSTER = {"ARTIFACT_MANIFEST.json"} | {"prepared/"+x for x in SOURCES +
 ("AFFINE_INPUT_V1.json", "EXECUTION_PROTOCOL.json", "ACTUAL_FREEZE.json")} | {
 "actual/"+x for x in ("CALL_INTENT.json", "AFFINE_WITNESS.private.json", "AFFINE_TRACE.json",
 "AFFINE_SUMMARY.json", "child.stdout", "child.stderr")}
SEG = (
 ("teacher_hidden", 0, 6144, "5c4183279a4df4f13f449d1e202399f5cbff43d64f18139329504d93ebacb4b0"),
 ("protect_hidden", 6144, 16384, "669d88a76032fd23471b7ea5ed0054ca3cb741ec128b9808a25c91acb9916f5b"),
 ("original_rows", 22528, 1536, "c0fcabdea987c63fa53b1dff8e15dce557ce64e607e2990ab5b46c26324f30ab"),
 ("rows", 24064, 1536, "ec4d3bcfa142c962a25308b1be9b8300083116e91c099b88a556a1d6aeba978e"),
 ("row_ids", 25600, 24, "63590eff9d42e916dfa709c74533bffac52436044056dafcb230a98096266da4"))
CAPS = {"INTENT.json":8192, "OPTIMUM_RNE_ROWS_F32_LE.private.bin":1536,
 "ROUNDING_RESIDUALS.private.json":262144, "POSTPROCESS_RECEIPT.json":65536}
SHA = re.compile(r"[0-9a-f]{64}")
HEX = re.compile(r"-?(?:0|[1-9a-f][0-9a-f]*)")
DYADIC = re.compile(r"(-?)0x1\.([0-9a-f]{13})p([+-][0-9]+)")
T, ERRORS, WRITES, STAGE = {}, [], {}, "entry"

class Failure(Exception):
  pass

def need(v, code):
  if not v:
    raise Failure(code)

def tick(key, n=1):
  T[key] = T.get(key, 0) + n

def error(stage, exc):
  return {"stage":stage, "type":type(exc).__name__,
      "code":str(exc) if isinstance(exc, Failure) else "ORDINARY_EXCEPTION",
      "errno":exc.errno if isinstance(exc, OSError) else None}

def clock(fn):
  try:
    v = fn()
    return v if math.isfinite(v) else None
  except Failure:
    raise
  except BaseException:
    return None

START, CPU_START = clock(time.monotonic), clock(time.process_time)

def ident(raw):
  tick("hash_calls"); tick("hashed_bytes", len(raw))
  return {"bytes":len(raw), "sha256":hashlib.sha256(raw).hexdigest()}

def pin(p):
  return {"bytes":p[0], "sha256":p[1]}

def close_fd(fd):
  tick("closes_attempted")
  try:
    os.close(fd); tick("closes_returned")
    return True
  except BaseException as exc:
    ERRORS.append(error("close", exc))
    return False

def read_file(path, cap, expected):
  tick("file_reads_attempted")
  fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
  tick("file_opens_returned")
  try:
    a = os.fstat(fd)
    need(stat.S_ISREG(a.st_mode) and a.st_size <= cap, "FILE_KIND_SIZE")
    chunks, size = [], 0
    while size <= cap:
      tick("read_syscalls_attempted")
      block = os.read(fd, min(1048576, cap + 1-size))
      tick("read_syscalls_returned"); tick("file_bytes_returned", len(block))
      if not block:
        break
      chunks.append(block); size += len(block)
    raw = b"".join(chunks); tick("file_reads_returned")
    b = os.fstat(fd)
    need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns) ==
       (b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns), "FILE_CHANGED")
    need(len(raw) == a.st_size and len(raw) <= cap, "FILE_EXTENT")
    got = ident(raw); need(got == pin(expected), "FILE_PIN")
  finally:
    closed = close_fd(fd)
  need(closed, "FILE_CLOSE")
  tick("file_reads_validated")
  return raw, got

def parse_json(raw):
  def pairs(items):
    out = {}
    for k,v in items:
      need(k not in out, "DUPLICATE_JSON_KEY"); out[k] = v
    return out
  def reject(unused):
    raise Failure("NONFINITE_JSON")
  tick("json_decodes_attempted")
  value = json.loads(raw, object_pairs_hook=pairs, parse_float=str, parse_constant=reject)
  tick("json_decodes_returned")
  return value

def rat(v):
  tick("rational_records_attempted")
  need(type(v) is dict and set(v) == {"numerator_hex","denominator_hex"}, "RATIONAL_FIELDS")
  a,b = v["numerator_hex"],v["denominator_hex"]
  need(type(a) is str and type(b) is str and len(a)<=1478 and len(b)<=1477 and
     HEX.fullmatch(a) and HEX.fullmatch(b), "RATIONAL_HEX")
  n,d = int(a,16),int(b,16); tick("rational_records_decoded")
  need(d>0 and format(n,"x")==a and format(d,"x")==b and
     max(abs(n).bit_length(),d.bit_length())<=5906 and math.gcd(n,d)==1, "RATIONAL_CANONICAL_BITS")
  tick("rational_records_validated")
  return n,d

def units(word):
  e,f = (word>>23)&255,word&0x7fffff
  need(e!=255, "NONFINITE_F32")
  n = f if e==0 else ((1<<23)|f)<<(e-1)
  return -n if word>>31 else n

def words(raw):
  need(len(raw)%4==0, "WORD_EXTENT")
  w,u = [],[]
  for i in range(0,len(raw),4):
    tick("input_f32_decodes_attempted")
    z = int.from_bytes(raw[i:i+4],"little")
    w.append(z); u.append(units(z)); tick("input_f32_decodes_completed")
  return w,u

def normalized(n,e):
  if n==0:
    return 0,1
  s = min(e,(abs(n)&-abs(n)).bit_length()-1)
  return n>>s,1<<(e-s)

def scaled(n,e):
  a,b = normalized(n,e)
  return {"numerator_hex":format(a,"x"), "denominator_hex":format(b,"x")}

def exact(v):
  return {"numerator_hex":format(v.numerator,"x"), "denominator_hex":format(v.denominator,"x")}

def controls(fn):
  z,t,s=Fraction(0),Fraction(1,1<<24),Fraction(1,1<<150)
  f,o=(1<<128)-(1<<104),(1<<128)-(1<<103)
  cases=[
   (z,0,0x00000000),(z,1,0x80000000),(s,0,0x00000000),(-s,0,0x80000000),
   (3*s,0,0x00000002),(-3*s,0,0x80000002),
   (((1<<24)-1)*s,0,0x00800000),(-((1<<24)-1)*s,0,0x80800000),
   (1+t,0,0x3f800000),(-1-t,0,0xbf800000),
   (1+3*t,0,0x3f800002),(-1-3*t,0,0xbf800002),
   (1+t+Fraction(1,1<<80),0,0x3f800001),(-1-t-Fraction(1,1<<80),0,0xbf800001),
   (Fraction(f),0,0x7f7fffff),(Fraction(-f),0,0xff7fffff),
   (Fraction(o-1),0,0x7f7fffff),(Fraction(1-o),0,0xff7fffff),
   (Fraction(o),0,0x7f800000),(Fraction(-o),0,0xff800000)]
  out=[]
  for index,(x,sign,want) in enumerate(cases):
    tick("control_calls_attempted")
    r=fn(x,zero_sign=sign); tick("control_calls_returned")
    status="overflow" if ((want>>23)&255)==255 else "finite"
    need(r["bits"]==want and r["status"]==status,"CONTROL_WORD_STATUS")
    if status=="finite":
      need(r["value"]==Fraction(units(want),1<<149) and r["error"]==r["value"]-x,"CONTROL_VALUE")
      tick("control_finite")
    else:
      need(r["value"] is None and r["error"] is None,"CONTROL_OVERFLOW")
      tick("control_overflow")
    out.append({"case":index,"word_hex":format(want,"08x"),"status":status})
  for index,x in ((20,Fraction(1<<32768)),(21,Fraction(1,1<<32768))):
    tick("control_calls_attempted")
    try:
      fn(x); tick("control_calls_returned")
    except ValueError as exc:
      need(str(exc)=="INPUT_BIT_CAP","CONTROL_REJECTION")
      tick("control_expected_rejections")
      out.append({"case":index,"status":"expected_rejection"})
    else:
      raise Failure("CONTROL_MISSING_REJECTION")
  need((T["control_calls_attempted"],T["control_calls_returned"],T["control_finite"],
     T["control_overflow"],T["control_expected_rejections"])==(22,20,18,2,2),"CONTROL_COUNTS")
  return out

def archive_members(raw):
  selected, ids = {},{}
  tick("zip_opens_attempted")
  with zipfile.ZipFile(io.BytesIO(raw)) as z:
    tick("zip_opens_returned")
    entries = z.infolist()
    need(len(entries)==17 and {e.filename for e in entries}==ROSTER and
       not z.comment and sum(e.file_size for e in entries)<=ARCHIVE[0], "ZIP_ROSTER")
    for e in entries:
      need(e.compress_type==zipfile.ZIP_STORED and e.compress_size==e.file_size and
         e.flag_bits==0 and stat.S_ISREG(e.external_attr>>16), "ZIP_MEMBER_METADATA")
    def take(name,cap,expected=None):
      tick("zip_members_attempted")
      with z.open(name) as f:
        data = f.read(cap+1)
        tick("zip_members_returned"); tick("member_bytes_returned",len(data))
      need(len(data)==z.getinfo(name).file_size and len(data)<=cap, "MEMBER_EXTENT")
      got = ident(data); ids[name] = got
      if expected is not None:
        need(got==expected, "MEMBER_PIN")
      tick("zip_members_validated")
      return data
    m = parse_json(take("ARTIFACT_MANIFEST.json",32768))
    need(m["schema"]=="pft.exact-affine.archive-manifest.v1" and
       set(m["members"])==ROSTER-{"ARTIFACT_MANIFEST.json"}, "MANIFEST_ROSTER")
    for name,p in PINS.items():
      need(m["members"][name]==pin(p), "MANIFEST_PIN")
      selected[name] = parse_json(take(name,p[0],pin(p)))
    summary = selected["actual/AFFINE_SUMMARY.json"]
    trace_pin = summary["trace_identity"]
    need(set(trace_pin)=={"bytes","sha256"} and trace_pin["bytes"]==3870 and
       type(trace_pin["sha256"]) is str and SHA.fullmatch(trace_pin["sha256"]) and
       m["members"]["actual/AFFINE_TRACE.json"]==trace_pin, "TRACE_PIN_FROM_SEALED_SUMMARY")
    selected["actual/AFFINE_TRACE.json"] = parse_json(
      take("actual/AFFINE_TRACE.json",3870,trace_pin))
  tick("zip_closes_completed")
  return selected,ids

def inputs_and_evidence(data,ids):
  w,v,s,t=(data[n] for n in ("actual/AFFINE_WITNESS.private.json",
   "prepared/AFFINE_INPUT_V1.json","actual/AFFINE_SUMMARY.json","actual/AFFINE_TRACE.json"))
  r=w["result"]; c=r["context"]
  need(w["schema"]=="pft.exact-affine.full-witness.v1" and
   r["schema"]=="pft.exact-affine.result.v1" and r["version"]=="exact-affine-lift-v1","WITNESS_SCHEMA")
  need(s["status"]=="completed" and s["completed"] is True and s["errors"]==[] and
   s["source_and_input_unchanged"] is True and s["core_calls_attempted"]==s["core_calls_returned"]==1 and
   s["witness_identity"]==ids["actual/AFFINE_WITNESS.private.json"] and s["binding"]==c,"ORIGINAL_BINDING")
  need(type(r["rank"]) is int and r["rank"]==s["rank"]==44 and r["pivot_columns"]==list(range(44)) and
   r["all_original_constraints_verified"] is True and t["core"]["completed"]==1 and
   t["core"]["work_validated"]==906554 and t["core"]["max_returned_fraction_bits"]==5906,"INHERITED_IDEAL")
  need(v["head_row_ids"]==c["head_row_ids"]==[0,2502,4797] and
   c["parent_sha256"]==v["parent_head_metadata"]["sha256"],"PARENT_ROWS")
  cap=v["capsule"]
  need(cap["data_identity"]==pin(CAPSULE) and len(cap["segments"])==6 and
   type(cap["data_base64"]) is str and len(cap["data_base64"])==56012,"CAPSULE_METADATA")
  tick("base64_decodes_attempted")
  raw=base64.b64decode(cap["data_base64"],validate=True)
  tick("base64_decodes_returned"); tick("capsule_bytes_decoded",len(raw))
  need(ident(raw)==pin(CAPSULE),"CAPSULE_PIN")
  chunks=[]
  for j,(name,offset,size,sha) in enumerate(SEG):
    entry=cap["segments"][j]; part=raw[offset:offset+size]
    need(entry["name"]==name and entry["offset"]==offset and entry["bytes"]==size and
     entry["array"]["sha256"]==sha and ident(part)==pin((size,sha)),"SEGMENT")
    chunks.append(part); tick("used_segments")
  rows=[int.from_bytes(chunks[4][i:i+8],"little",signed=True) for i in (0,8,16)]
  tick("i64_decodes",3); need(rows==[0,2502,4797],"ROW_IDS")
  tw,tu=words(chunks[0]); pw,pu=words(chunks[1])
  parent_words,P=words(chunks[2]); old_words,Y=words(chunks[3])
  H=[pu[i:i+128] for i in range(0,4096,128)]+[tu[i:i+128] for i in range(0,1536,128)]
  K=[list(col) for col in zip(*H)]
  need(len(v["constraint_order"])==44,"COLUMN_ORDER")
  order=[]
  for i,e in enumerate(v["constraint_order"]):
    protected,j=i<32,i if i<32 else i-32
    need(e["role"]==("kl_protect" if protected else "kl_teacher") and
     e["index_within_role"]==j and e["call_id"]==(77+j if protected else 65+j),"COLUMN_ROLE")
    order.append({key:e[key] for key in ("role","index_within_role","call_id","hidden_sha256")})
  need(len(v["wanted_delta_f64"])==12 and all(len(row)==3 for row in v["wanted_delta_f64"]),"D_SHAPE")
  D=[[0]*44 for unused in range(3)]
  for i,row in enumerate(v["wanted_delta_f64"]):
    for j,text in enumerate(row):
      tick("d_decodes_attempted")
      m=DYADIC.fullmatch(text); need(m is not None,"D_HEX")
      e=int(m[3])-52; need(-56<=e<=-49,"D_EXPONENT")
      D[j][32+i]=(-1 if m[1] else 1)*int("1"+m[2],16)<<(298+e)
      tick("d_decodes_completed")
  need(c["stored_f32_sha256"]==r["provided_stored_f32"]["sha256"]==SEG[3][3],"OLD_Y_IDENTITY")
  return r,s,c,K,H,[P[i:i+128] for i in (0,128,256)],Y,parent_words,old_words,D,order

def integer(n, cap=565):
  T["max_integer_bits"]=max(T.get("max_integer_bits",0),abs(n).bit_length())
  need(abs(n).bit_length()<=cap,"INTEGER_BIT_CAP")
  return n

def response(rows,H):
  out=[]
  for row in rows:
    values=[]
    for h in H:
      total=0
      for a,b in zip(row,h):
        tick("dot_mul_attempted"); need(T["dot_mul_attempted"]<=50688,"DOT_WORK_CAP")
        product=integer(a*b); tick("dot_mul_returned")
        total=integer(total+product); tick("dot_add_returned")
      values.append(total)
    out.append(values)
  return out

def problem_sha(K,P,B,Y):
  h=hashlib.sha256()
  def feed(b):
    tick("problem_hash_bytes",len(b)); need(T["problem_hash_bytes"]<=8388608,"PROBLEM_HASH_CAP")
    h.update(b)
  feed(b"pft.exact-affine.problem.v1\n")
  for name,matrix,e in (("K",K,149),("P",P,149),("B",B,298),("Y",Y,149)):
    feed((name+":"+str(len(matrix))+":"+str(len(matrix[0]))+"\n").encode("ascii"))
    for row in matrix:
      for value in row:
        a,b=normalized(value,e)
        feed((format(a,"x")+"/"+format(b,"x")+"\n").encode("ascii"))
        tick("problem_hash_scalars")
  feed(b"dual:none\n")
  return h.hexdigest()

def process(data,ids,fn):
  r,s,c,K,H,P,Yflat,pw,yw,D,order=inputs_and_evidence(data,ids)
  Y=[Yflat[i:i+128] for i in (0,128,256)]
  PK=response(P,H)
  B=[]
  for j in range(3):
    row=[]
    for i in range(44):
      row.append(integer(PK[j][i]+D[j][i])); tick("rhs_additions")
    B.append(row)
  need(problem_sha(K,P,B,Y)==c["problem_sha256"] and T["problem_hash_scalars"]==6532,"SEMANTIC_PROBLEM")
  optimum=r["optimum"]
  need(type(optimum) is list and len(optimum)==3 and
     all(type(row) is list and len(row)==128 for row in optimum),"OPTIMUM_SHAPE")
  new_words,new_units=[],[]
  for j in range(3):
    for l in range(128):
      n,d=rat(optimum[j][l]); x=Fraction(n,d)
      tick("actual_rne_attempted")
      rounded=fn(x,zero_sign=int(pw[j*128+l]==0x80000000)); tick("actual_rne_returned")
      need(rounded["status"]=="finite","ACTUAL_RNE_OVERFLOW")
      word=rounded["bits"]; need(type(word) is int and 0<=word<(1<<32),"ACTUAL_WORD")
      value=units(word); tick("new_f32_words_validated")
      new_words.append(word); new_units.append(value); tick("actual_rne_validated")
  N=[new_units[i:i+128] for i in (0,128,256)]
  RN,RY=response(N,H),response(Y,H)
  for j in range(3):
    for i in range(44):
      RN[j][i]=integer(RN[j][i]-B[j][i],563)
      RY[j][i]=integer(RY[j][i]-B[j][i],563); tick("residual_subtractions",2)
  old=r["provided_stored_f32"]; rr=old["residual_actual_minus_target"]
  need(len(rr)==3 and all(len(row)==44 for row in rr),"OLD_RESIDUAL_SHAPE")
  for j in range(3):
    for i in range(44):
      a,b=rat(rr[j][i]); need(RY[j][i]*b==a*(1<<298),"OLD_RESIDUAL_MISMATCH")
      tick("rational_cross_multiplications",2); tick("old_residual_witness_checks")

  def energy(matrix):
    total=0
    for j in range(3):
      for l in range(128):
        diff=matrix[j][l]-P[j][l]; tick("energy_subtractions")
        square=integer(diff*diff); tick("energy_squares")
        total=integer(total+square); tick("energy_additions")
    return total
  en,ey=energy(N),energy(Y)
  an,bn=rat(r["optimum_objective"]); ay,by=rat(old["objective"])
  need(ey*by==ay*(1<<299),"OLD_OBJECTIVE_MISMATCH"); tick("rational_cross_multiplications",2)
  need(s["ideal_optimum_objective"]==r["optimum_objective"] and
     s["stored_f32_objective"]==old["objective"],"SUMMARY_OBJECTIVES")
  feasible_n=all(x==0 for row in RN for x in row)
  feasible_y=all(x==0 for row in RY for x in row)
  need(type(old["equalities_exact"]) is bool and old["equalities_exact"]==feasible_y and
     s["stored_f32_equalities_exact"]==feasible_y and not feasible_y and
     old["optimum_gap_only_if_feasible"] is None and
     s["stored_optimum_gap_only_if_feasible"] is None,"FIXED_OLD_Y_STATUS")
  cn,cy,cs=Fraction(en,1<<299),Fraction(ey,1<<299),Fraction(an,bn)
  gn,gy=cn-cs,cy-cs
  need(not feasible_n or gn>=0,"NEW_FEASIBLE_OBJECTIVE")
  raw=b"".join(w.to_bytes(4,"little") for w in new_words)
  need(len(raw)==1536 and T["input_f32_decodes_completed"]==6400 and
     T["actual_rne_validated"]==384 and T["old_residual_witness_checks"]==132 and
     T["dot_mul_returned"]==50688 and T["d_decodes_completed"]==36,"FINAL_COUNTS")
  xp=[format(a^b,"08x") for a,b in zip(new_words,pw)]
  xy=[format(a^b,"08x") for a,b in zip(new_words,yw)]
  return raw,{
   "schema":"pft.affine-rne.residuals.v1","context":c,"column_order":order,
   "inherited_ideal":{"rank":44,"original_equations_verified":True,"re_solved_here":False,
             "original_core_work":906554,"max_original_fraction_bits":5906},
   "new_rows":ident(raw),"shape":[3,128],"dtype":"float32-little-endian",
   "zero_policy":"exact zero keeps parent negative zero only; otherwise +0",
   "residual_denominator_power_of_two":298,
   "new_residual_numerators_hex":[[format(x,"x") for x in row] for row in RN],
   "old_Y_residual_numerators_hex":[[format(x,"x") for x in row] for row in RY],
   "new_exact_equalities":feasible_n,"old_Y_exact_equalities":feasible_y,
   "old_residuals_match_original_witness":True,
   "new_protected_STORED_residual_le_1_over_5000":
    all(5000*abs(RN[j][i])<=1<<298 for j in range(3) for i in range(32)),
   "new_update_squared":scaled(en,298),"old_Y_update_squared":scaled(ey,298),
   "new_half_squared_objective":exact(cn),"old_Y_half_squared_objective":exact(cy),
   "inherited_ideal_objective":exact(cs),
   "new_minus_ideal_signed_difference":exact(gn),"old_Y_minus_ideal_signed_difference":exact(gy),
   "new_optimum_gap_ONLY_if_feasible":exact(gn) if feasible_n else None,
   "old_Y_optimum_gap_ONLY_if_feasible":None,
   "xor_parent_words_hex":[xp[i:i+128] for i in (0,128,256)],
   "xor_old_Y_words_hex":[xy[i:i+128] for i in (0,128,256)],
   "word_differences":{"parent":sum(a!=b for a,b in zip(new_words,pw)),
             "old_Y":sum(a!=b for a,b in zip(new_words,yw))},
   "native_gate":None,"candidate_installed":False,"new32_numeric_words":0,
   "scope":"stored arithmetic only; no new native margin/argmax/EOS/quality evaluation"}

def write_output(out,name,raw):
  need(len(raw)<=CAPS[name],"OUTPUT_CAP")
  rec=WRITES[name]={"attempted":1,"bytes_returned":0,"completed":0}
  path=os.path.join(out,name); partial=path+".partial"
  fd=os.open(partial,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_CLOEXEC|os.O_NOFOLLOW,0o600)
  try:
    while rec["bytes_returned"]<len(raw):
      n=os.write(fd,raw[rec["bytes_returned"]:])
      need(n>0,"WRITE_ZERO"); rec["bytes_returned"]+=n
  finally:
    closed=close_fd(fd)
  need(closed,"OUTPUT_CLOSE")
  os.rename(partial,path); rec["completed"]=1
  return ident(raw)

def encode(value,cap):
  raw=(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode("ascii")
  need(len(raw)<=cap,"JSON_OUTPUT_CAP")
  return raw

def set_limits():
  need(sys.platform=="linux" and (3,11)<=sys.version_info[:2]<=(3,14),"PLATFORM")
  for kind,limit in ((resource.RLIMIT_CPU,(29,30)),(resource.RLIMIT_AS,(134217728,)*2),
   (resource.RLIMIT_FSIZE,(1048576,)*2),(resource.RLIMIT_CORE,(0,0)),(resource.RLIMIT_NOFILE,(32,32))):
    resource.setrlimit(kind,limit)
  cpus=os.sched_getaffinity(0); need(bool(cpus),"AFFINITY")
  os.sched_setaffinity(0,{min(cpus)})
  os.nice(max(0,15-os.getpriority(os.PRIO_PROCESS,0)))
  def stop(signum,frame):
    raise Failure("DEADLINE_OR_CPU")
  signal.signal(signal.SIGALRM,stop); signal.signal(signal.SIGXCPU,stop); signal.alarm(35)
  return {"cpu":list(resource.getrlimit(resource.RLIMIT_CPU)),
   "as":list(resource.getrlimit(resource.RLIMIT_AS)),
   "affinity":sorted(os.sched_getaffinity(0)),"wall_alarm_seconds":35}

def main():
  global STAGE
  created=False; before={}; after={}; outputs={}; controls_result=[]; limits=None
  report={"schema":"pft.affine-rne.receipt.v1","completed":False}
  try:
    need(len(sys.argv)==4 and SHA.fullmatch(sys.argv[3]),"ARGUMENTS")
    archive,out=map(os.path.abspath,sys.argv[1:3]); own=os.path.abspath(__file__)
    helper=os.path.join(os.path.dirname(own),"round_binary32_exact_draft.py")
    limits=set_limits(); os.mkdir(out,0o700); created=True
    STAGE="sources_before"
    own_pin=(os.stat(own,follow_symlinks=False).st_size,sys.argv[3])
    unused,before["postprocessor"]=read_file(own,32768,own_pin)
    code,before["rounding"]=read_file(helper,RNE_PIN[0],RNE_PIN)
    module=types.ModuleType("_pinned_rne")
    exec(compile(code,"pinned_round_binary32_exact.py","exec"),module.__dict__)
    fn=module.round_binary32_exact
    outputs["INTENT.json"]=write_output(out,"INTENT.json",encode({
     "archive":pin(ARCHIVE),"sources":before,"one_invocation":True,
     "limits":limits},CAPS["INTENT.json"]))
    STAGE="literal_rounding_controls"; controls_result=controls(fn)
    STAGE="archive"; raw,report["archive"]=read_file(archive,ARCHIVE[0],ARCHIVE)
    data,report["members_read"]=archive_members(raw)
    STAGE="postprocess"; rows,result=process(data,report["members_read"],fn)
    STAGE="sources_after"
    unused,after["postprocessor"]=read_file(own,32768,own_pin)
    unused,after["rounding"]=read_file(helper,RNE_PIN[0],RNE_PIN)
    need(before==after and not ERRORS,"SOURCE_AFTER")
    STAGE="outputs"
    outputs["OPTIMUM_RNE_ROWS_F32_LE.private.bin"]=write_output(
     out,"OPTIMUM_RNE_ROWS_F32_LE.private.bin",rows)
    outputs["ROUNDING_RESIDUALS.private.json"]=write_output(out,"ROUNDING_RESIDUALS.private.json",
     encode(result,CAPS["ROUNDING_RESIDUALS.private.json"]))
    report["completed"]=True
  except BaseException as exc:
    ERRORS.append(error(STAGE,exc))
  end,cpu=clock(time.monotonic),clock(time.process_time)
  report.update({"stage":STAGE,"errors":ERRORS,"controls":controls_result,"counts":T,"writes":WRITES,
   "sources_before":before,"sources_after":after,"outputs":outputs,"limits":limits,"python":sys.version,
   "wall_before_receipt":end-START if end is not None and START is not None else None,
   "cpu_before_receipt":cpu-CPU_START if cpu is not None and CPU_START is not None else None,
   "whole_process_cost":None,"archive_full_read_after":False,
   "source_after_complete":bool(before) and before==after,"model_solver_npz_native_calls":0})
  try:
    need(created,"NO_NEW_OUTPUT_DIRECTORY")
    write_output(out,"POSTPROCESS_RECEIPT.json",encode(report,CAPS["POSTPROCESS_RECEIPT.json"]))
  except BaseException as exc:
    ERRORS.append(error("receipt",exc)); report["completed"]=False
  message=encode({"completed":report["completed"] and not ERRORS,"errors":ERRORS,"counts":T},4096)
  offset=0
  while offset<len(message):
    n=os.write(1,message[offset:]); need(n>0,"STDOUT_ZERO"); offset+=n
  signal.alarm(0)
  return 0 if report["completed"] and not ERRORS else 1

if __name__=="__main__":
  try:
    exit_code=main()
  except BaseException as exc:
    try:
      os.write(2,("POSTPROCESS_UNHANDLED:"+type(exc).__name__[:128]+"\n").encode("ascii","replace")[:256])
    except BaseException:
      pass
    exit_code=2
  raise SystemExit(exit_code)
