"""Read-only independent audit of a fixed saved HIA shared-drive learning chain.
No .so loads, native calls, compilation, fitting, or new research data.
"""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
import hashlib,json,math,struct,time,zipfile
BASE=Path("/home/qian-qi/hepta-seven-cell-4f93-ordinary26")
SRC=BASE/"hia_temporal_drive_learning_native"
BUILD=BASE/"shared_drive_native_build_v1"
EV=BASE/"shared_drive_native_evidence_v1"
DELIVERY=BASE/"shared_drive_native_delivery_v1"
OUT=Path(__file__).resolve().parent
START=time.perf_counter()
C=Counter();SEEN={}
S,Q,P=1<<24,1<<16,1<<12
TICKS=(64,128,64,256);TARGET=(S//8,-S//16);Y=tuple(F(x,S) for x in TARGET)
FWD="temporal_be_q24";VJP="temporal_be_vjp_q16";LOSS="terminal_loss_adjoint_q16";UPDATE="shared_drive_update_q12"
MODULES=(FWD,VJP,LOSS,UPDATE);INVALID,HOLD=0xffffffff,0xfffffffe
PINS={
 "result":"e723bc2ef9c7b434cc1a37fdb396d910fd4b50e2e32777920a91da87ee061cb1",
 "source":"c3dcc059c3cc61a603a388aef387addf2590e3112e1467d94e602857232e4521",
 "build":"6f4ab976983727604dfc35cbd0488075e803099e8ca67f2cd3b35b117a296da8",
 "archive":"f154324dd7dc690ee22d1230efa6a8d10afb2f53756f14a1a218caf68e5be1c3",
 "archive_manifest":"a50547d91d335ca48165afff4c4ace89f0e5a4821b718b0c54c38fd1a3cbe245"}
def ok(v,k):
    if not v:raise AssertionError(k)
    C[k]+=1
def digest(b):return hashlib.sha256(b).hexdigest()
def raw(p):
    p=Path(p);b=p.read_bytes();pin=digest(b)
    if p in SEEN:ok(SEEN[p]==pin,"retained_file_still_identical")
    else:SEEN[p]=pin
    return b
def sha(p):return digest(raw(p))
def read(p):return json.loads(raw(p))
def ratio(v):
    v=F(v);return [str(v.numerator),str(v.denominator)]
def rat(x):
    ok(type(x) is list and len(x)==2 and all(type(v) is str for v in x),"decimal_string_rational")
    return F(int(x[0]),int(x[1]))
def n2(v):return sum((x*x for x in v),F())
def near(v):return math.floor(F(v)+F(1,2))
def unpack(fmt,b):return struct.unpack(fmt,b)
def rdiff(a,b):return tuple(x-y for x,y in zip(a,b))
# Closed-form inverse, independent from producer's Gaussian elimination oracle.
def inverse(v,ticks,transpose=False):
    delta=F(ticks,256);a=1+delta;b=delta/2;den=a*a+b*b
    x,y=v
    return ((a*x+b*y)/den,(-b*x+a*y)/den) if transpose else ((a*x-b*y)/den,(b*x+a*y)/den)
def shadow(v):
    z=(F(),F());out=[z]
    for t in TICKS:
        d=F(t,256);z=inverse(tuple(x+d*y for x,y in zip(z,v)),t);out.append(z)
    return out
# Exact sensitivity S=a I+b J, scalar Hessian, and all conservative recurrences.
s=shadow((F(1),F(0)))[-1];a,b=s;s2=a*a+b*b
ok((a,b,s2)==(F(4579364,6416429),F(1547282,6416429),F(3641380,6416429)),"exact_sensitivity_and_hessian")
ok(shadow((F(0),F(1)))[-1]==(-b,a),"sensitivity_complex_structure")
vstar=((a*Y[0]+b*Y[1])/s2,(-b*Y[0]+a*Y[1])/s2)
ok(F(49,100)<=s2<1 and s2<=F(59,75)**2,"singular_bounds")
ok(0<1-s2/2<=F(151,200) and n2(Y)<F(9,64)**2 and n2(vstar)<=F(45,224)**2,"contractive_fixed_target_geometry")
ez=[F()]
for t in TICKS:ez.append(ez[-1]/(1+F(t,256))+F(1,S))
ea=ez[-1]+F(1,Q);eg=F();rb=[]
for t in reversed(TICKS):
    d=F(t,256);c=1/(1+d);part=d*c*ea+(d+1)/Q
    eg+=part;ea=c*ea+F(1,Q);rb.append((ea,part))
ee=eg+F(2,P);nu=eg/2+F(1,P);drive_bound=F(45,224)+nu/F(49,200)
gap=F(25,64)*ez[-1]+ez[-1]**2/2
ok(eg==F(925439,7549747200) and ee==F(4611839,7549747200),"two_stage_vjp_and_q12_error_budget")
ok(drive_bound==F(747790079,3699376128)<F(1,4),"uniform_drive_ball")
ok(gap==F(1022361769,20266198323167232),"loss_gap_exact_denominator")
bounds={"gradient_error":eg,"effective_gradient_error":ee,"terminal_forward_error":ez[-1],
 "max_forward_error":max(ez),"update_noise":nu,"uniform_drive_norm_bound":drive_bound,"uniform_loss_gap":gap}

r=read(EV/"RESULT.json");m=read(EV/"SOURCE_MANIFEST.json");build=read(BUILD/"BUILD_RESULT.json")
inp=read(BUILD/"BUILD_INPUT.json")
for p,k in ((EV/"RESULT.json","result"),(EV/"SOURCE_MANIFEST.json","source"),(BUILD/"BUILD_RESULT.json","build"),
            (DELIVERY/"shared_drive_native_complete.zip","archive"),(DELIVERY/"EVIDENCE_MANIFEST.json","archive_manifest")):
    ok(sha(p)==PINS[k],"external_fixed_artifact_pin")
ok(r["status"]==build["status"]=="PASS" and r["source_unchanged"],"saved_build_and_execution_pass")
ok(m["files"]==r["source_files"]==build["source_files"]==inp["source_files"] and len(m["files"])==16,"exact_16_file_source_registry")
ok(m["build_result_sha256"]==r["build_result_sha256"]==PINS["build"],"learning_build_binding")
ok(inp["pre_registered_contract_revision"]=="94af7e86b3cd86ae6a217aca19eb4645d5b4a128","pre_execution_contract_revision")
for n,pin in m["files"].items():
    ok(sha(SRC/n)==sha(BUILD/"source_snapshot"/n)==pin,"source_snapshot_and_current_bytes")
ok("fn.restype=ctypes.c_uint32" in raw(SRC/"native_runtime.py").decode(),"runtime_u32_return_declaration")
design=read(SRC/"DESIGN_RATIONALS.json")["values"]
for k,v in bounds.items():
    ok(rat(design[k]["ratio"])==v and F.from_float(design[k]["bound_float_upward"])>=v,"design_exact_bound_and_upward_float")
    ok(F.from_float(r["bounds_upward"][k])>=v and r["bounds_upward"][k]==design[k]["bound_float_upward"],"result_upward_bound_binding")
for k,v in {"s_a":a,"s_b":b,"s_squared":s2,"vstar_x":vstar[0],"vstar_y":vstar[1]}.items():
    ok(rat(design[k]["ratio"])==v and design[k]["nearest_float"]==float(v),"non_bound_exact_ratios")
correction=read(SRC/"PREFLIGHT_CORRECTION.json")
ok(correction["native_learning_calls"]==0 and not correction["protocol_target_steps_learning_rate_changed"]
   and correction["corrected_design_sha256"]==sha(SRC/"DESIGN_RATIONALS.json")
   and correction["correct_loss_gap_denominator_text"]=="20266198323167232","preflight_correction_scope")
compiler_root=BASE/"compiler_source";bootstrap=BASE/"compiler_bootstrap_round3"
ok(len(inp["compiler_source_export"])==254,"compiler_source_count")
for n,pin in inp["compiler_source_export"].items():ok(sha(compiler_root/n)==pin,"compiler_source_bytes")
ok(sha(bootstrap/"B3.image.bin")==inp["B3_sha256"]==build["compiler_sha256"]
   =="8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a"
   and len(raw(bootstrap/"B3.image.bin"))==679927,"fixed_original_B3")
ok(sha(bootstrap/"RECOVERY_BUILD_RESULT.json")==inp["compiler_recovery_receipt_sha256"],"compiler_recovery_receipt_pin")
ok(set(build["modules"])==set(MODULES),"all_four_built_entries")
for name in MODULES:
    item=build["modules"][name];rec=item["compiler_receipt"]
    hia=raw(BUILD/(name+".hepta"));prepared=raw(BUILD/(name+".input.bin"))
    obj=raw(BUILD/(name+".o"));image=raw(BUILD/(name+".output.bin"))
    ok(digest(hia)==item["source_sha256"],"hia_source_identity")
    ok(prepared==b"hia-asm.v1 hepta.hia.program.v9 selfhost_elf\n"+hia.split(b"\n",1)[1],"only_build_module_header_substitution")
    ok(digest(prepared)==rec["source_sha256"]==rec["input_sha256"] and len(prepared)==rec["input_bytes"],"actual_compiler_input_binding")
    ok(digest(obj)==item["object"]["object_sha256"]==rec["produced_sha256"]
       and obj==image[:len(obj)] and digest(image)==rec["output_sha256"],"compiled_object_and_output_prefix")
    ok(obj[:4]==b"\x7fELF" and unpack("<HH",obj[16:20])==(1,62),"elf64_relocatable_machine")
    ok(rec["artifact_sha256"]==inp["B3_sha256"] and rec["abi_status"]==0
       and rec["produced_bytes"]==len(obj) and rec["source_unchanged"],"compiler_native_receipt_consistency")
    lib=raw(BUILD/item["library"])
    ok(digest(lib)==item["library_sha256"] and len(lib)==item["library_bytes"],"actual_library_identity")
    ok(item["existing_kernel"]==(name in (FWD,VJP)),"old_and_new_kernel_scope")
    if name in (FWD,VJP):ok(hia==raw(SRC/"pinned"/(name+".hepta")),"old_kernel_exact_reuse")
archive=read(DELIVERY/"ARCHIVE_RESULT.json");am=read(DELIVERY/"EVIDENCE_MANIFEST.json")
ok(archive["status"]=="PASS" and archive["sha256"]==PINS["archive"] and archive["bytes"]==2867485
   and archive["manifest_sha256"]==PINS["archive_manifest"],"complete_archive_receipt")
with zipfile.ZipFile(DELIVERY/"shared_drive_native_complete.zip") as z:
    names=z.namelist();expected=set(am["payload_files"])
    ok(len(names)==len(set(names))==364 and set(names)==expected|{"ARCHIVE_MANIFEST.json"} and len(expected)==363,"complete_archive_entry_set")
    ok(z.read("ARCHIVE_MANIFEST.json")==raw(DELIVERY/"EVIDENCE_MANIFEST.json"),"embedded_manifest_bytes")
    prefixes={"build":BUILD,"evidence":EV,"source":SRC,"compiler_source":compiler_root,"compiler_bootstrap_round3":bootstrap}
    for n,item in am["payload_files"].items():
        payload=z.read(n);prefix,rest=n.split("/",1)
        ok(len(payload)==item["bytes"] and digest(payload)==item["sha256"],"all_363_archive_payloads")
        ok(payload==raw(prefixes[prefix]/rest),"archive_payload_equals_retained_bytes")

def oracle(name,src,out,ws):
    # Validate only the finite documented ABI and evaluate exact arithmetic;
    # never dispatch a program or construct a new runtime experiment.
    if name==LOSS:
        if (len(src),len(out),len(ws))!=(16,16,0):return INVALID,out
        zx,zy,yx,yy=unpack("<4i",src)
        if any(abs(v)>S//4 for v in (zx,zy,yx,yy)) or zx*zx+zy*zy>(S//4)**2 or yx*yx+yy*yy>(S//4)**2:return INVALID,out
        ex,ey=zx-yx,zy-yy
        return 16,struct.pack("<iiQ",near(F(ex,256)),near(F(ey,256)),ex*ex+ey*ey)
    if name==UPDATE:
        if len(ws)!=8 or len(out)!=24:return INVALID,out
        count,reserved,ux,uy=unpack("<HHhh",ws)
        if not 1<=count<=16 or reserved or abs(ux)>P//4 or abs(uy)>P//4:return INVALID,out
        if len(src)!=24*count or ux*ux+uy*uy>(P//4)**2:return INVALID,out
        grads=[unpack("<6i",src[24*i:24*(i+1)])[4:] for i in range(count)]
        if any(abs(x)>Q or abs(y)>Q or x*x+y*y>Q*Q for x,y in grads):return INVALID,out
        gx,gy=(sum(v[j] for v in grads) for j in range(2))
        nx,ny=(near(F(32*u-g,32)) for u,g in ((ux,gx),(uy,gy)))
        if abs(nx)>P//4 or abs(ny)>P//4 or nx*nx+ny*ny>(P//4)**2:return HOLD,out
        return 24,struct.pack("<hhIqq",nx,ny,0,gx,gy)
    if name==FWD:
        ok((len(src),len(out),len(ws))==(8,8,24),"forward_fixed_abi")
        t,h,l,o,ux,uy=unpack("<QQHhhh",ws)
        ok(h==1 and l==256 and o==128 and t in (0,*TICKS),"forward_fixed_coefficient_domain")
        z=tuple(F(x,S) for x in unpack("<ii",src));v=(F(ux,P),F(uy,P))
        value=inverse(tuple(x+F(t,256)*y for x,y in zip(z,v)),t)
        return 8,struct.pack("<ii",*(near(x*S) for x in value))
    if name==VJP:
        ok((len(src),len(out),len(ws))==(16,24,20),"vjp_fixed_abi")
        t,h,l,o=unpack("<QQHh",ws)
        ok(h==1 and l==256 and o==128 and t in (0,*TICKS),"vjp_fixed_coefficient_domain")
        zx,zy,ax,ay=unpack("<4i",src)
        beta=inverse((F(ax,Q),F(ay,Q)),t,transpose=True)
        bi=tuple(near(x*Q) for x in beta);bx,by=(F(x,Q) for x in bi)
        z0,z1=F(zx,S),F(zy,S);delta=F(t,256)
        v=(-delta*(bx*z0+by*z1),delta*(by*z0-bx*z1),delta*bx,delta*by)
        return 24,struct.pack("<6i",*bi,*(near(x*Q) for x in v))
    raise AssertionError("unrecognized native module")
events=[json.loads(line) for line in raw(EV/"NATIVE_TRACE.jsonl").decode().splitlines()]
ok(len(events)==718,"718_before_after_events")
calls=[];bylabel={};counts={s:Counter() for s in ("scientific","control")}
nanos={s:Counter() for s in counts};statuses=Counter()
guards=[[bytes([0x92+i])*16,bytes([0xe2+i])*16] for i in range(3)]
for i in range(359):
    pre,post=events[2*i:2*i+2]
    ok(pre["event"]=="before" and post["event"]=="after" and pre["call"]==post["call"]==i+1,"359_contiguous_call_pairs")
    ok(all(pre[k]==post[k] for k in ("module","scope","label")),"trace_call_identity")
    ok(pre["label"] not in bylabel,"unique_trace_call_label")
    pb=tuple(bytes.fromhex(v) for v in pre["buffers_hex"]);qb=tuple(bytes.fromhex(v) for v in post["buffers_hex"])
    ok(len(pb)==len(qb)==3 and [len(b) for b in pb]==[len(b) for b in qb],"trace_buffer_lengths")
    for e in (pre,post):
        ok([[bytes.fromhex(v) for v in g] for g in e["guards_hex"]]==guards,"all_original_guard_bytes")
    ok(pb[0]==qb[0] and pb[2]==qb[2],"read_only_source_workspace")
    status,expected=oracle(pre["module"],*pb)
    ok(pre["expected_status"]==post["status"]==status and qb[1]==expected,"all_saved_native_outputs_equal_exact_oracle")
    if status in (INVALID,HOLD):ok(pb==qb,"domain_rejection_has_no_stores")
    ok(type(post["native_ns"]) is int and post["native_ns"]>=0,"nonnegative_native_elapsed")
    row=dict(pre=pre,post=post,before=pb,after=qb)
    calls.append(row);bylabel[pre["label"]]=row
    counts[pre["scope"]][pre["module"]]+=1;nanos[pre["scope"]][pre["module"]]+=post["native_ns"]
    statuses[(pre["scope"],status)]+=1
expectedcounts={"scientific":{FWD:132,VJP:128,LOSS:33,UPDATE:32},"control":{FWD:4,VJP:4,LOSS:9,UPDATE:17}}
ok({s:dict(v) for s,v in counts.items()}==expectedcounts==r["native_counts"]==r["observed_call_prefix"],"exact_module_and_scope_counts")
ok({s:dict(v) for s,v in nanos.items()}==r["native_ns"]==r["native_ns_prefix"],"native_elapsed_from_all_calls")
ok(all(c["pre"]["scope"]==("control" if i<34 else "scientific") for i,c in enumerate(calls)),"controls_before_scientific_path")
ok(statuses[("control",INVALID)]==15 and statuses[("control",HOLD)]==2
   and all(c["post"]["status"]<HOLD for c in calls[34:]),"control_rejections_and_all_scientific_successes")

USED=set()
def take(label,name,src,ws,n,scope="scientific"):
    c=bylabel[label];pre,post=c["pre"],c["post"]
    ok(pre["module"]==name and pre["scope"]==scope and c["before"][0]==src
       and c["before"][2]==ws and len(c["before"][1])==n and post["status"]==n,"native_output_to_input_chain")
    USED.add(label);return c["after"][1]
# The retained zero-time control also connects actual bytes through the chain.
z=bytes(8);drive0=struct.pack("<hh",37,-29);zs=[z]
for t in range(4):
    z=take(f"control/zero-time-forward-{t}",FWD,z,struct.pack("<QQHh",0,1,256,128)+drive0,8,"control");zs.append(z)
loss0=take("control/zero-time-loss",LOSS,z+struct.pack("<ii",*TARGET),b"",16,"control")
adj=loss0[:8];parts=[]
for t in reversed(range(4)):
    p=take(f"control/zero-time-vjp-{t}",VJP,zs[t+1]+adj,struct.pack("<QQHh",0,1,256,128),24,"control")
    ok(p==adj+bytes(16),"zero_time_exact_adjoint_identity")
    parts.append(p);adj=p[:8]
u0=take("control/zero-time-update",UPDATE,b"".join(parts),struct.pack("<HH",4,0)+drive0,24,"control")
ok(u0==drive0+bytes(20) and all(x==bytes(8) for x in zs),"zero_time_drive_and_state_unchanged")
def trajectory(i,drive):
    z=bytes(8);states=[z]
    for t,tick in enumerate(TICKS):
        z=take(f"iteration-{i}/forward-{t}",FWD,z,struct.pack("<QQHh",tick,1,256,128)+drive,8);states.append(z)
    loss=take(f"iteration-{i}/terminal",LOSS,z+struct.pack("<ii",*TARGET),b"",16)
    return states,loss
max_drive_norm2=F();max_state_error2=F();max_loss_gap=F()
def assess(states,drive,loss):
    global max_drive_norm2,max_state_error2,max_loss_gap
    v=tuple(F(x,P) for x in unpack("<hh",drive));ss=shadow(v)
    max_drive_norm2=max(max_drive_norm2,n2(v))
    ok(n2(v)<=drive_bound**2<F(1,4)**2,"actual_drive_within_proved_ball")
    for i,state in enumerate(states):
        z=tuple(F(x,S) for x in unpack("<ii",state));error=n2(rdiff(z,ss[i]))
        max_state_error2=max(max_state_error2,error)
        ok(error<=ez[i]**2,"all_actual_state_errors_within_recurrence")
        ok(n2(z)<=F(1,4)**2,"actual_state_inside_loss_domain")
    residual=rdiff(ss[-1],Y);obj=n2(residual)/2
    g=(a*residual[0]+b*residual[1],-b*residual[0]+a*residual[1])
    observed=F(unpack("<iiQ",loss)[2],2*S*S)
    actual=tuple(F(x,S) for x in unpack("<ii",states[-1]))
    ok(observed==n2(rdiff(actual,Y))/2,"terminal_loss_is_actual_Q24_exact_square")
    ok(abs(observed-obj)<=gap,"both_native_loss_endpoints_bounded")
    max_loss_gap=max(max_loss_gap,abs(observed-obj))
    adj=tuple(F(x,Q) for x in unpack("<ii",loss[:8]))
    ok(n2(rdiff(adj,residual))<=(ez[-1]+F(1,Q))**2 and n2(adj)<F(1,2)**2,"terminal_adjoint_initial_bound")
    return v,ss,obj,g,observed
rows=[json.loads(line) for line in raw(EV/"LEARNING_TRACE.jsonl").decode().splitlines()]
ok(len(rows)==32 and [x["iteration"] for x in rows]==list(range(32)),"32_unique_planned_updates")
drive=bytes(4);states,loss=trajectory(0,drive)
ok(bylabel["iteration-0/terminal"]["pre"]["call"]==39,"initial_control_and_forward_prefix")
initial=F(unpack("<iiQ",loss)[2],2*S*S)
changed=guaranteed=decreased=nonincreased=0;max_ge2=F();plateaus=[];last_loss=None
for iteration,row in enumerate(rows):
    v,ss,obj,g,observed=assess(states,drive,loss)
    adj=loss[:8];exact_adj=rdiff(ss[-1],Y);parts=[];revrows=[];exact_sum=(F(),F())
    for ri,t in enumerate(reversed(range(4))):
        tick=TICKS[t]
        part=take(f"iteration-{iteration}/vjp-{t}",VJP,states[t+1]+adj,struct.pack("<QQHh",tick,1,256,128),24)
        values=unpack("<6i",part)
        beta=inverse(exact_adj,tick,transpose=True);contrib=tuple(F(tick,256)*x for x in beta)
        be2=n2(rdiff(tuple(F(x,Q) for x in values[:2]),beta))
        ge2=n2(rdiff(tuple(F(x,Q) for x in values[4:]),contrib))
        ok(be2<=rb[ri][0]**2 and ge2<=rb[ri][1]**2,"all_128_reverse_error_recursions")
        ok(n2(tuple(F(x,Q) for x in values[:2]))<=64 and n2(tuple(F(x,Q) for x in values[4:]))<=1,"retained_vjp_and_sum_input_domains")
        revrows.append({"time_index":t,"beta_error_squared":ratio(be2),"drive_error_squared":ratio(ge2),
            "beta_bound":ratio(rb[ri][0]),"drive_bound":ratio(rb[ri][1])})
        exact_sum=tuple(x+y for x,y in zip(exact_sum,contrib));parts.append(part)
        adj=part[:8];exact_adj=beta
    ok(exact_sum==g,"reverse_shared_drive_gradient_identity")
    output=take(f"iteration-{iteration}/update",UPDATE,b"".join(parts),struct.pack("<HH",4,0)+drive,24)
    ux,uy,reserved,gx,gy=unpack("<hhIqq",output)
    totals=tuple(sum(unpack("<6i",p)[4+j] for p in parts) for j in range(2))
    ok((gx,gy)==totals and reserved==0,"native_exact_signed_i64_gradient_sum")
    ng=tuple(F(x,Q) for x in totals);ge2=n2(rdiff(ng,g));max_ge2=max(max_ge2,ge2)
    ok(ge2<=eg*eg,"all_32_full_gradient_error_bounds")
    next_drive=output[:4];next_states,next_loss=trajectory(iteration+1,next_drive)
    nv,nss,nobj,ng_shadow,nobserved=assess(next_states,next_drive,next_loss)
    rounding=n2(tuple(w-(u-h/2) for u,w,h in zip(v,nv,ng)))
    effective=n2(tuple(2*(u-w)-h for u,w,h in zip(v,nv,g)))
    ok(rounding<=F(1,P)**2 and effective<=ee*ee,"actual_q12_parameter_and_effective_gradient_error")
    gain=(n2(g)-ee*ee)/4
    ok(nobj<=obj-gain,"all_conditional_shadow_descent_bounds")
    bound_guarantees=gain>2*gap
    if bound_guarantees:ok(nobserved<observed,"bound_guaranteed_actual_native_loss_descents")

    expected_row={"iteration":iteration,"native_call_start_exclusive":39+10*iteration,"native_call_end":49+10*iteration,
        "drive_q12":list(unpack("<hh",drive)),"next_drive_q12":[ux,uy],"sum_gradient_q16":list(totals),
        "shadow_gradient":[ratio(x) for x in g],"gradient_error_squared":ratio(ge2),"gradient_bound":ratio(eg),
        "parameter_rounding_error_squared":ratio(rounding),"effective_gradient_error_squared":ratio(effective),
        "effective_gradient_bound":ratio(ee),"native_loss":ratio(observed),"next_native_loss":ratio(nobserved),
        "shadow_loss":ratio(obj),"next_shadow_loss":ratio(nobj),"loss_gap_bound":ratio(gap),
        "guaranteed_shadow_gain":ratio(gain),"bound_guarantees_native_descent":bound_guarantees,
        "native_loss_decreased":nobserved<observed,"reverse_checks":revrows}
    ok(row==expected_row,"all_32_saved_learning_rows_exact")
    ok(bylabel[f"iteration-{iteration}/vjp-3"]["pre"]["call"]==40+10*iteration
       and bylabel[f"iteration-{iteration}/update"]["pre"]["call"]==44+10*iteration
       and bylabel[f"iteration-{iteration+1}/terminal"]["pre"]["call"]==49+10*iteration,"actual_per_update_call_order")
    changed+=next_drive!=drive;guaranteed+=bound_guarantees
    decreased+=nobserved<observed;nonincreased+=nobserved<=observed
    if next_drive==drive:plateaus.append(iteration)
    drive,states,loss=next_drive,next_states,next_loss;last_loss=nobserved
ok(len(USED)==335 and {c["pre"]["label"] for c in calls if c["pre"]["scope"]=="scientific"}<=USED,"all_325_scientific_calls_linked")
ok((changed,guaranteed,decreased,nonincreased)==(18,15,18,32),"observed_change_descent_and_plateau_counts")
ok(r["drive_changed_updates"]==changed and r["bound_supported_native_descents"]==guaranteed
   and r["observed_native_strict_descents"]==decreased and r["observed_native_nonincreasing_steps"]==nonincreased,"reported_learning_counts")
ok(r["updates_completed"]==r["updates_planned"]==r["completed_update_prefix"]==32,"complete_update_prefix")
ok(r["native_calls"]==359 and r["scientific_native_calls"]==325 and r["control_native_calls"]==34,"all_reported_call_totals")
ok(r["initial_native_loss"]==ratio(initial)==["5","512"]
   and r["final_native_loss"]==ratio(last_loss)==["2069729","35184372088832"]
   and r["final_drive_q12"]==list(unpack("<hh",drive))==[534,-538],"initial_and_final_native_results")
ok(rat(r["max_gradient_error_squared"])==max_ge2 and rat(r["gradient_error_bound"])==eg
   and rat(r["effective_gradient_error_bound"])==ee and rat(r["native_loss_gap_bound"])==gap,"all_reported_extrema_and_exact_bounds")
ok(r["controls"]==dict(native_calls=34,zero_time_no_information=True,invalid_rejections=15,
                     candidate_HOLD_rejections=2,valid_loss_controls=3,valid_update_controls=4),"control_summary_matches_finite_trace")
ok(r["finite_training_fixture_only"] and r["generalization_claim"] is False
   and r["RSI_claim"] is False and r["adoptions"]==0,"finite_claim_scope")
for p,pin in SEEN.items():ok(hashlib.sha256(p.read_bytes()).hexdigest()==pin,"all_reviewed_bytes_unchanged")
report={
 "schema":"hepta.native-shared-drive.independent-review.v1","status":"PASS_SCOPED_REVIEW",
 "method":"Read-only exact rational/byte-chain recomputation over saved 359 native calls and 32 learning rows; no producer modules imported or native libraries loaded.",
 "external_pins":PINS,"delivery_git_tree":"cb448b6e5643c22e3c13a432b8e49c85869ed771",
 "complete_archive_payloads_checked":363,"compiler_source_files_checked":254,"learning_source_files_checked":16,
 "before_after_events_checked":718,"native_calls_checked":359,"native_calls_executed_by_reviewer":0,
 "scientific_calls_checked":325,"control_calls_checked":34,"learning_rows_exactly_equal":32,
 "native_counts":r["native_counts"],"native_ns_from_trace":{s:dict(v) for s,v in nanos.items()},
 "preflight_representation_correction_resolved":True,"checks":dict(C),
 "sensitivity":{"a":ratio(a),"b":ratio(b),"hessian_scalar":ratio(s2)},
 "bounds":{k:ratio(v) for k,v in bounds.items()},
 "initial_loss":ratio(initial),"final_loss":ratio(last_loss),"final_drive_q12":list(unpack("<hh",drive)),
 "drive_changed_updates":changed,"strict_native_descents":decreased,"bound_supported_native_descents":guaranteed,
 "nonincreasing_updates":nonincreased,"unchanged_drive_iterations_zero_based":plateaus,
 "max_gradient_error_squared":ratio(max_ge2),"max_actual_drive_norm_squared":ratio(max_drive_norm2),
 "max_observed_state_error_squared":ratio(max_state_error2),"max_observed_loss_gap":ratio(max_loss_gap),
 "all_retained_inputs_unchanged":True,"retained_files_hashed":len(SEEN),
 "execution_wall_ns_retained":r["wall_ns"],"execution_cpu_ns_retained":r["process_cpu_ns"],
 "review_wall_seconds":time.perf_counter()-START,
 "limitations":["One fixed two-parameter, 32-update finite numerical qualification; no generalized learner or neural system performance claim.",
 "Exact gradients are of the smooth backward-Euler shadow; no claim to differentiate the discontinuous integer quantization map.",
 "Both VJP stages and Q12 parameter rounding are explicitly included; strict descent is conditional, not required at every step.",
 "A replay audit of retained traces cannot independently attest unseen runtime behavior outside the finite ABI domains and inputs.",
 "No native calls, compiler calls, fits, calibration, adoption, durable attempt recovery, service deployment, or RSI were performed by this review.",
 "lambda and omega are fixed; Adam, learned time constants, task generalization, and product owner integration remain outside scope."]}
report["reviewer_correction"]={"previous_job":"1a29681a693-d253-1da2",
 "previous_checker_sha256":hashlib.sha256((BASE/"shared_drive_native_independent_review_v1/CHECK.py").read_bytes()).hexdigest(),
 "error":"complete_archive_entry_set failed before trace validation: reviewer assumed embedded manifest name EVIDENCE_MANIFEST.json; actual ZIP name is ARCHIVE_MANIFEST.json.",
 "correction":"Only the two embedded ZIP entry references changed; outside evidence manifest retains EVIDENCE_MANIFEST.json.",
 "author_artifacts_changed":False,"native_experiments_rerun":False}
with (OUT/"REVIEW_RESULT.json").open("x") as f:json.dump(report,f,indent=2,sort_keys=True,allow_nan=False);f.write("\n")
print(json.dumps({"status":report["status"],"result_sha256":hashlib.sha256((OUT/"REVIEW_RESULT.json").read_bytes()).hexdigest(),
 "source_files":16,"archive_payloads":363,"trace_calls":359,"rows":32,
 "counts":[changed,guaranteed,decreased,nonincreased],"plateaus":plateaus,"review_wall_seconds":report["review_wall_seconds"]}))
