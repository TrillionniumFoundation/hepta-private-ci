"""Inspect retained ELF and existing objdump bytes only. No dlopen or subprocess."""
import hashlib, json, os, re, struct, sys, traceback
from pathlib import Path
ROOT = Path("/home/qian-qi/hepta-cell-fcf2-version-trace-q24-20261223-v1")
RAW = ROOT / "cloud-build-retained-v1/raw"
OUT = ROOT / "cloud-build-retained-v1/frame-review-v1"
def need(ok, why):
    if not ok: raise ValueError(why)
def sha(b): return hashlib.sha256(b).hexdigest()
def put(path, value):
    with path.open("xb") as f:
        f.write((json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n").encode())
        f.flush(); os.fsync(f.fileno())
def elf(raw):
    need(raw[:6] == b"\x7fELF\x02\x01", "ELF class/endianness")
    h = struct.unpack_from("<16sHHIQQQIHHHHHH",raw)
    need(h[2] == 62 and h[11] == 64 and 0 < h[12] < 128, "ELF section geometry")
    need(h[6] + h[11]*h[12] <= len(raw) and h[13] < h[12], "ELF section bounds")
    s = [struct.unpack_from("<IIQQQQIIQQ",raw,h[6]+i*h[11]) for i in range(h[12])]
    string = raw[s[h[13]][4]:s[h[13]][4]+s[h[13]][5]]
    result = {}
    for row in s:
        need(row[0] < len(string), "section name")
        name = string[row[0]:].split(b"\0",1)[0].decode()
        if name:
            need(name not in result, "duplicate section")
            need(row[1] == 8 or row[4]+row[5] <= len(raw), "section extent")
            result[name] = {"row":row,"bytes":raw[row[4]:row[4]+row[5]] if row[1] != 8 else b""}
    return h,s,result
def main():
    os.umask(0o077); OUT.mkdir(mode=0o700)
    answer={"schema":"hepta.version_trace_q24.machine_stack_review.v1","status":"FAIL",
            "new_compiler_f0":0,"new_application_f0":0,"scope":"Retained ELF/text/static call graph only."}
    try:
        obj=(RAW/"build/trace.o").read_bytes(); lib=(RAW/"build/libversion_trace.so").read_bytes()
        dis=(RAW/"OBJECT_DISASSEMBLY.stdout").read_bytes(); program_raw=(RAW/"rendered/program.json").read_bytes()
        need(sha(obj)=="98f5fb74931f65c830df6246c29200ed5cdd2fa183788c23f18f0d4328875485","object pin")
        need(sha(lib)=="160c7044eadcf84925ee2488e5bfd1042c8e76558ddfb5d340e07f60ce1a9668","library pin")
        need(sha(dis)=="50bdf5a2953b2fc53447dd3db44f0887562d2bb9f472c17f816cac32d2370ef0","disassembly pin")
        need(sha(program_raw)=="60a7d97c748455c719d72f846792477b8702e36f0aabef100df9f08627f34e69","program pin")
        oh,os_,osec=elf(obj); lh,ls,lsec=elf(lib)
        text=osec[".text"]["bytes"]
        need(oh[1]==1 and lh[1]==3 and text==lsec[".text"]["bytes"] and len(text)==79073,"REL/DYN text equality")
        need(lh[9]==56 and lh[5]+lh[9]*lh[10]<=len(lib),"program headers")
        ph=[struct.unpack_from("<IIQQQQQQ",lib,lh[5]+i*56) for i in range(lh[10])]
        stack=[p for p in ph if p[0]==0x6474e551]
        need(len(stack)==1 and stack[0][1]&1==0,"non-executable linked stack")
        sym=lsec[".dynsym"]["row"]; strings=ls[sym[6]]
        names=lib[strings[4]:strings[4]+strings[5]]
        symbols=[]
        for offset in range(sym[4],sym[4]+sym[5],24):
            item=struct.unpack_from("<IBBHQQ",lib,offset)
            name=names[item[0]:].split(b"\0",1)[0].decode()
            if name: symbols.append({"name":name,"info":item[1],"section":item[3],"value":item[4],"size":item[5]})
        f0=[x for x in symbols if x["name"]=="f0"]
        need(len(f0)==1 and f0[0]["value"]==lsec[".text"]["row"][3],"linked export entry")
        instructions=[]; next_address=0
        for line_no,line in enumerate(dis.decode().splitlines(),1):
            fields=line.split("\t")
            if len(fields)<3 or not re.fullmatch(r"\s*[0-9a-f]+:",fields[0]): continue
            address=int(fields[0].strip()[:-1],16); body=bytes.fromhex(fields[1])
            assembly=" ".join(fields[2:]).strip()
            need(body and "(bad)" not in assembly and assembly,"decoded instruction")
            need(address==next_address,"contiguous complete disassembly")
            next_address += len(body)
            need(text[address:address+len(body)]==body,"disassembler actual byte equality")
            pieces=assembly.split(None,1)
            instructions.append({"address":address,"bytes":body,"mnemonic":pieces[0],
                                 "operands":pieces[1] if len(pieces)>1 else "","line":line_no,"assembly":assembly})
        need(next_address==len(text),"whole text decoded")
        by_address={x["address"]:i for i,x in enumerate(instructions)}
        starts=[x["address"] for x in instructions if x["mnemonic"]=="push" and x["operands"]=="%rbp"]
        program=json.loads(program_raw); core_names=[x["name"] for x in program["functions"]]
        need(core_names==["f0","scalar_ok","state_ok","slot_ok","transition_status","rne"] and len(starts)==7,"actual seven prologues")
        labels=["ABI entry"]+core_names; functions=[]; allowed_stack=set()
        ret_addresses={x["address"] for x in instructions if x["mnemonic"]=="ret"}
        for fi,begin in enumerate(starts):
            end=starts[fi+1] if fi+1<len(starts) else len(text)
            chunk=[x for x in instructions if begin<=x["address"]<end]
            need(chunk[0]["assembly"]=="push   %rbp" or (chunk[0]["mnemonic"],chunk[0]["operands"])==("push","%rbp"),"frame push")
            need((chunk[1]["mnemonic"],chunk[1]["operands"])==("mov","%rsp,%rbp"),"frame base")
            k=2; frame=0; steps=[]
            while k<len(chunk):
                match=re.fullmatch(r"\$0x([0-9a-f]+),%rsp",chunk[k]["operands"])
                if chunk[k]["mnemonic"]!="sub" or not match: break
                n=int(match.group(1),16); need(0<n<=4096,"fixed bounded frame page")
                frame+=n; steps.append(n); k+=1
                if k<len(chunk) and (chunk[k]["mnemonic"],chunk[k]["operands"])==("mov","(%rsp),%rax"): k+=1
            need(frame>0 and frame%16==0 and chunk[-1]["mnemonic"]=="ret","aligned fixed frame")
            for x in chunk[:k]: allowed_stack.add(x["address"])
            prologue_end=chunk[k]["address"]; calls=[]; branch_count=0; offsets=[]
            for j,x in enumerate(chunk):
                mnemonic,operand=x["mnemonic"],x["operands"]
                need(not any(r in operand for r in ("%xmm","%ymm","%zmm")),"unexpected vector memory width")
                if "%rsp" in operand or "%esp" in operand or "%spl" in operand or "%sp" in operand:
                    need(x["address"] in allowed_stack,"stack register used beyond fixed prologue")
                need(not any(r in operand for r in ("%ebp", "%bpl", "%bp")), "partial frame pointer use")
                if "%rbp" in operand and x["address"] not in allowed_stack:
                    matches=list(re.finditer(r"(-?0x[0-9a-f]+)?\(%rbp\)",operand))
                    rest=re.sub(r"(-?0x[0-9a-f]+)?\(%rbp\)","MEM",operand)
                    need(matches and "%rbp" not in rest,"unexpected frame pointer use")
                    for match in matches:
                        value=int(match.group(1) or "0",16); offsets.append(value)
                        need(-frame<=value<=-8,"stack slot outside allocated frame")
                if mnemonic.startswith(("push","pop","enter")):
                    need(x["address"]==begin and mnemonic=="push" and operand=="%rbp","additional stack operation")
                if mnemonic=="leave":
                    need(j+1<len(chunk) and chunk[j+1]["mnemonic"]=="ret","leave continuation")
                if mnemonic=="ret":
                    need(j>0 and chunk[j-1]["mnemonic"]=="leave" and not operand,"return balance")
                if mnemonic=="call":
                    need(re.fullmatch(r"[0-9a-f]+(?: <[^>]+>)?",operand) is not None,"indirect call")
                    target=int(operand.split()[0],16)
                    need(x["bytes"][0]==0xe8 and len(x["bytes"])==5
                         and x["address"]+5+int.from_bytes(x["bytes"][1:],"little",signed=True)==target,"call encoding")
                    need(target in starts,"call not at declared prologue")
                    calls.append({"address":x["address"],"target":target})
                if mnemonic.startswith("j"):
                    need(re.fullmatch(r"[0-9a-f]+(?: <[^>]+>)?",operand) is not None,"indirect jump")
                    target=int(operand.split()[0],16)
                    need(prologue_end<=target<end and target in by_address and target not in ret_addresses,"branch crosses function/prologue/epilogue")
                    body=x["bytes"]
                    if body[0] in (0xe9,0xeb) or 0x70<=body[0]<=0x7f or body[0]==0xe3: displacement=body[1:]
                    else:
                        need(body[:1]==b"\x0f" and 0x80<=body[1]<=0x8f,"branch encoding"); displacement=body[2:]
                    need(x["address"]+len(body)+int.from_bytes(displacement,"little",signed=True)==target,"decoded branch target")
                    branch_count+=1
                need(mnemonic not in {"syscall","sysenter","int","iret","iretq","retf"},"unexpected external/control instruction")
            functions.append({"name":labels[fi],"address":begin,"end":end,"frame_bytes":frame,
                              "probe_steps":steps,"saved_rbp_bytes":8,"incoming_return_bytes":8,
                              "stack_slot_min":min(offsets) if offsets else None,
                              "stack_slot_max":max(offsets) if offsets else None,
                              "branches":branch_count,"calls":calls})
        graph={f["address"]:sorted({x["target"] for x in f["calls"]}) for f in functions}
        table={f["address"]:f for f in functions}
        def deepest(node, active):
            need(node not in active,"recursive graph")
            candidates=[deepest(child,active|{node}) for child in graph[node]]
            cost,path=max(candidates,default=(0,[]),key=lambda x:x[0])
            return table[node]["frame_bytes"]+16+cost,[node]+path
        maximum,path=deepest(0,set())
        need(starts==[0,0x4e,0x7a0e,0xcce7,0x108c8,0x12518,0x13236],"actual function starts")
        need(graph=={0:[0x4e],0x4e:[0x7a0e,0xcce7,0x12518,0x13236],0x7a0e:[],
                     0xcce7:[0x108c8],0x108c8:[],0x12518:[],0x13236:[]},"actual expected direct call graph")
        need(maximum==29232,"maximum fixed native stack")
        answer.update(status="PASS_READ_ONLY",object_sha256=sha(obj),library_sha256=sha(lib),
                      actual_text_sha256=sha(text),object_library_text_equal=True,whole_text_bytes=len(text),
                      decoded_instructions=len(instructions),functions=functions,symbols=symbols,
                      maximum_native_call_stack_bytes=maximum,maximum_call_path=[table[a]["name"] for a in path],
                      stack_includes="Each live fixed frame plus saved RBP and incoming return address; includes external entry return.",
                      scope_limit="Incremental generated-library stack, not whole Python/ctypes process stack or numeric correctness.",
                      stack_alignment="Each entry is 8 mod16; push RBP and 16-aligned frame leaves each call site aligned16.",
                      no_application_execution=True,root_application_go_still_required=True)
    except BaseException: answer["error"]=traceback.format_exc()
    put(OUT/"FRAME_CHECK_V1.json",answer)
    print(json.dumps(answer,sort_keys=True),flush=True)
    return 0 if answer["status"]=="PASS_READ_ONLY" else 1
if __name__=="__main__": raise SystemExit(main())
