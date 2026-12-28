"""Lossless transport of the already compiled original Q147 problem.
No optimizer, coefficient fitting, floating dot, or witness selection.
"""
import gzip,hashlib,json,struct,zipfile
from fractions import Fraction as F
from io import BytesIO
from pathlib import Path
MAGIC=b"HQ147FR1"
SHARED_NAMES=("SHARED_H_OLD.f64le","SHARED_H_NEW.f64le",
 "SHARED_NEW_GROUP_IDS.i32le","SHARED_ROW_IDENTITIES.i32le",
 "SHARED_RHS.f64le","SHARED_PARAMETERS.f64le",
 "SHARED_R3_MODEL.json.gz","SHARED_EXACT_CONTRACT.zip")
def need(ok,message):
 if not ok:raise ValueError(message)
def integer_bytes(n):
 need(n>=0,"unsigned integer")
 return n.to_bytes((n.bit_length()+7)//8,"little")
def rationals_encode(values):
 out=bytearray(MAGIC+struct.pack("<I",len(values)))
 for x in values:
  n,d=integer_bytes(abs(x.numerator)),integer_bytes(x.denominator)
  out.extend(struct.pack("<BII",int(x<0),len(n),len(d)));out.extend(n);out.extend(d)
 return bytes(out)
def rationals_decode(raw):
 need(raw[:8]==MAGIC and len(raw)>=12,"rational codec header")
 total=struct.unpack_from("<I",raw,8)[0];pos=12;values=[]
 for unused in range(total):
  need(pos+9<=len(raw),"complete rational record")
  sign,ns,ds=struct.unpack_from("<BII",raw,pos);pos+=9
  need(sign in (0,1) and ds>0 and pos+ns+ds<=len(raw),"finite canonical rational lengths")
  nr,dr=raw[pos:pos+ns],raw[pos+ns:pos+ns+ds];pos+=ns+ds
  need((not nr or nr[-1]!=0) and dr[-1]!=0 and (nr or sign==0),"minimal integer encoding")
  n,d=int.from_bytes(nr,"little"),int.from_bytes(dr,"little")
  value=F(-n if sign else n,d)
  need(abs(value.numerator)==n and value.denominator==d,"reduced original rational")
  values.append(value)
 need(pos==len(raw),"no trailing rational data")
 return values
def row_bytes(hidden,w,u,old):
 need(len(hidden)==392 and w!=u,"one original H49 block")
 result=[0]*147
 for action,negative in ((w,False),(u,True)):
  if action not in (1,2,3):continue
  start=49*(action-1)
  for j,word in enumerate(struct.unpack("<49Q",hidden)):
   result[start+j]=0 if old and word&((1<<63)-1)==0 else word^((1<<63) if negative else 0)
 return struct.pack("<147Q",*result)
def canonical(value):
 return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def emit(np,c,root,out,protocol,count,budget,save,write):
 budget("shared_codec_begin",0)
 gids=list(c["groups"]);ids=c["identities"]
 need(len(gids)==4448 and len(ids)==13165,"complete shared extents")
 need(all(type(x) is int and -(1<<31)<=x<(1<<31) for row in ids for x in row)
      and all(type(x) is int and 0<=x<(1<<31) for x in gids),"int32 identities without conversion loss")
 old=c["H"].tobytes();new=b"".join(c["groups"][g]["H"].tobytes() for g in gids)
 params=b"".join(a.tobytes() for a in
                (c["q0"],c["lower"],c["upper"],c["theta0"][147:],c["parent_words"]))
 need(len(old)==3215184 and len(new)==1743616 and len(params)==5488,"raw coefficient/686-word extents")
 raw=[old,new,struct.pack("<4448i",*gids),np.asarray(ids,dtype="<i4").tobytes(),
      c["rhs"].tobytes(),params,(Path(root)/"R3_MODEL.json.gz").read_bytes()]
 need(list(map(len,raw))==[3215184,1743616,17792,263300,105320,5488,162023],
      "predeclared base input byte account")
 pins=[]
 for name,b in zip(SHARED_NAMES[:-1],raw):
  p=write(Path(out)/name,b);pins.append(p)
  count["shared_raw_files_retained"]=count.get("shared_raw_files_retained",0)+1
 lookup={gid:new[j*392:(j+1)*392] for j,gid in enumerate(gids)}
 digest=hashlib.sha256()
 for i,(origin,row_id,gid,w,u) in enumerate(ids):
  if i%128==0:budget("lossless_coefficient_roundtrip",i)
  hidden=old[gid*392:(gid+1)*392] if origin==0 else lookup[gid]
  decoded=row_bytes(hidden,w,u,origin==0)
  need(decoded==c["A"][i].tobytes(),"same compiled coefficient words, including zero signs")
  digest.update(decoded)
  count["coefficient_codec_roundtrip_rows"]=count.get("coefficient_codec_roundtrip_rows",0)+1
 need(digest.hexdigest()==c["report"]["A"]["sha256"],"entire dense A SHA from lossless codec")
 active=[]
 for origin,row_id,gid,w,u in ids:
  if origin==0:active.append(c["old_original_rhs"][row_id])
  else:
   r=c["new_rows"][row_id]
   active.append(F(r["original_margin_exact"])-F(r["constant_difference_exact"]))
   count["exact_new_original_threshold_restorations"]=count.get("exact_new_original_threshold_restorations",0)+1
 old_const=[(i,rhs) for i,(r,rhs) in enumerate(zip(c["old_rows"],c["old_original_rhs"]))
            if r["witness"] not in (1,2,3) and r["unsafe"] not in (1,2,3)]
 new_const=[(r["row_index"],F(r["constant_difference_exact"]),r["competitor"]<r["witness"])
            for r in c["new_rows"] if not r["has_Q"]]
 trust=c["old_trust_d_exact"]
 need(len(active)==13165 and len(old_const)==11094 and len(new_const)==6022
      and len(trust)==8202,"no comparison or trust removed")
 values=active+[v for i,v in old_const]+[v for i,v,s in new_const]+trust
 encoded=rationals_encode(values)
 need(rationals_decode(encoded)==values,"all original active/constant/trust rationals lossless")
 count["rational_codec_values_roundtripped"]=len(values)

 metadata={
  "schema":"hepta.q147.compiled-exact-contract.v1",
  "matrix_A_sha256":c["report"]["A"]["sha256"],
  "matrix_rhs_sha256":c["report"]["rhs"]["sha256"],
  "identity_rows":13165,"identity_columns":["origin","original_row_id","group_index","witness","competitor"],
  "origin0":"original19959 including fixed old16","origin1":"saved Fresh5 original10322",
  "rational_ranges":{"active_original_rhs":[0,13165],"old_constant_original_rhs":[13165,24259],
                     "new_constant_differences":[24259,30281],"fixed_B_d":[30281,38483]},
  "old_constant_row_indices":[i for i,v in old_const],
  "old_constant_rule":"rhs + 2^-36 <= 0; original per-row E is zero",
  "new_constant_rows":[{"row_index":i,"strict_positive":s} for i,v,s in new_const],
  "fixed_B_trust_order":"original H group index0..8201; 1-d>=0 and 1+d>=0",
  "all_constant_and_trust_rows_checked_before_any_optimizer":True,
  "fixed_B_trust_reuse_requires_original_H_source_and_all49_B_words":True,
  "parameter_layout_f64_words":{"q0":[0,147],"lower":[147,294],"upper":[294,441],
                               "B49":[441,490],"parent196":[490,686]},
  "head_radius_squared_exact":"16",
  "outer_box_halfside_exact":str(c["halfside"]),
  "delta_exact":list(map(str,c["delta_exact"])),
  "inner_lower_exact":list(map(str,c["inner_lower_exact"])),
  "inner_upper_exact":list(map(str,c["inner_upper_exact"])),
  "old_source_pins":protocol["data_inputs"],
  "source_files":protocol["source_files"],
  "origin0_hidden_order":"original8202 group indices",
  "origin1_hidden_order":"SHARED_NEW_GROUP_IDS.i32le order; all4448 canonical witnesses",
  "not_an_actual_Actor_or_NDU_certificate":True,
  "caller_must_pin_completed_compilation_result_before_reuse":True}
 old_choices=[{k:center[k] for k in ("group","members","safe","witness","legal")}
              for center in c["old_centers"]]
 buf=BytesIO()
 with zipfile.ZipFile(buf,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  z.writestr("EXACT_VALUES.rationals",encoded)
  z.writestr("CONTRACT.json",canonical(metadata))
  z.writestr("OLD_GROUP_CHOICES.json",canonical(old_choices))
  z.writestr("COMMON_COMPILE_RESULT.json",canonical(c["report"]))
  for name in ("NEW_WITNESSES_BEFORE_LP.private.json.gz","NEW_FIXED_TARGET.private.json",
               "OLD_SELECTED_TARGET.json"):
   z.writestr(name,(Path(root)/name).read_bytes())
 contract=buf.getvalue()
 p=write(Path(out)/SHARED_NAMES[-1],contract);pins.append(p)

 total=sum(x["bytes"] for x in pins)
 reserve=262144
 account={"schema":"hepta.q147.downstream-private-input-account.v1",
  "data_files":pins,"data_file_count":8,"data_bytes":total,
  "base_seven_raw_files_bytes":5512723,"exact_contract_zip_bytes":len(contract),
  "raw_A_not_duplicated_in_next_input_package":True,
  "original_eleven_data_not_duplicated_in_next_input_package":True,
  "reserved_future_source_and_protocol_bytes":reserve,
  "reserved_file_count":2,"reserved_total_bytes":total+reserve,
  "fits_standard_private_input_with_reserve":len(pins)+2<=16 and total+reserve<=8388608
       and all(x["bytes"]<=4194304 for x in pins),
  "individual_file_cap":4194304,"total_input_cap":8388608,"file_count_cap":16,
  "final_caller_source_and_protocol_still_require_actual_full_byte_account":True,
  "next_training_or_native_execution_authorized":False}
 save("DOWNSTREAM_PRIVATE_INPUT_ACCOUNT.json",account)
 return account
