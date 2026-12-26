"""Inspect retained ELF and existing objdump bytes only. No dlopen or subprocess."""
import argparse, hashlib, json, os, re, stat, struct, sys, traceback
from pathlib import Path
SOURCE_SHA = "25326d9b008939fc615848ed321fe169b742fe6d87c823da6bd82beda255c51e"
PROGRAM_SHA = "63a91f2c3ccc03de14f008190b11100180b68ac2acfa5d762cb0b97cb5e405ec"
ENTRY_BYTES = bytes.fromhex(
    "554889e54883ec404889bdc0ffffff4889b5c8ffffff488995d0ffffff"
    "48898dd8ffffff4c8985e0ffffff4c898de8ffffff488dbdc0ffffff"
    "488db5f8ffffffe809000000488b85f8ffffffc9c3")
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
def read_pinned(item, maximum):
    path = Path(item["path"])
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and type(item["bytes"]) is int and 0 < item["bytes"] <= maximum
         and before.st_size == item["bytes"], "pinned file geometry")
    raw = path.read_bytes()
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    need(all(getattr(before,k)==getattr(after,k) for k in fields)
         and len(raw)==item["bytes"] and sha(raw)==item["sha256"], "pinned file changed")
    return raw, tuple(getattr(after,k) for k in fields)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-manifest", required=True, type=Path)
    parser.add_argument("--input-manifest-sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    need(__debug__, "unoptimized Python required")
    os.umask(0o077); OUT=args.output.resolve(); OUT.mkdir(mode=0o700)
    answer={"schema":"hepta.mem.direct-quarter.machine-stack-review.v1","status":"FAIL",
            "new_compiler_f0":0,"new_application_f0":0,"scope":"Retained ELF/text/static call graph only."}
    try:
        input_raw=args.input_manifest.read_bytes()
        need(len(input_raw)<=16384 and sha(input_raw)==args.input_manifest_sha256, "actual input manifest pin")
        incoming=json.loads(input_raw)
        need(incoming["schema"]=="hepta.mem.direct-quarter.actual-frame-input.v1"
             and incoming["source_manifest_sha256"]==SOURCE_SHA
             and incoming["build_authoritative_terminal_checked_by_root"] is True,
             "root actual build/collection gate")
        pins=incoming["files"]
        need(set(pins)=={"object","library","disassembly","program","build_result"}, "exact actual originals")
        maximum={"object":1048576,"library":1048576,"disassembly":4194304,
                 "program":131072,"build_result":65536}
        bodies={}; original_stats={}
        for name,item in pins.items():
            bodies[name],original_stats[name]=read_pinned(item,maximum[name])
        obj,lib,dis,program_raw=(bodies[n] for n in ("object","library","disassembly","program"))
        need(sha(program_raw)==PROGRAM_SHA, "actual R1 program pin")
        build=json.loads(bodies["build_result"])
        need(build["status"]=="PASS" and build["stage"]=="build"
             and build["source_manifest_sha256"]==SOURCE_SHA
             and build["compiler_f0_call_interval"]==[1,1] and build["application_f0_calls"]==0
             and build["result"]["library"]["bytes"]==len(lib)
             and build["result"]["library"]["sha256"]==sha(lib), "actual one-build lineage")
        oh,os_,osec=elf(obj); lh,ls,lsec=elf(lib)
        text=osec[".text"]["bytes"]
        need(oh[1]==1 and lh[1]==3 and text==lsec[".text"]["bytes"] and 78<len(text)<=1048576,"REL/DYN text equality")
        need(len(ENTRY_BYTES)==78 and text[:78]==ENTRY_BYTES, "exact six-argument SysV ABI entry")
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
        need(core_names==["f0"] and len(starts)==2,"actual ABI entry plus one Core function")
        first=program["functions"][0]
        need(first["returns"]==["u32"] and [x["type"] for x in first["params"]]==["readbuf","mutbuf","mutbuf"], "application u32 and three borrowed buffers")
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
                need(re.search(r"%(?:rbx|ebx|bx|bl|bh|r1[2-5](?:d|w|b)?)(?![a-z0-9])", operand) is None, "callee-saved non-RBP register used")
                need(re.search(r"%(?:fs|gs|cs|ss|ds|es)(?![a-z0-9])", operand) is None, "unexpected segment state")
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
                need(mnemonic not in {"syscall","sysenter","int","iret","iretq","retf","std","enter","loop","loope","loopne","lcall","ljmp"},"unexpected external/control instruction")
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
        need(starts==[0,0x4e],"actual direct-quarter function starts")
        need(graph=={0:[0x4e],0x4e:[]},"direct-quarter has no helper calls or recursion")
        need(0<maximum<(8<<20),"incremental native stack must fit the declared child stack")
        dynamic=lsec[".dynamic"]["bytes"]
        need(len(dynamic)%16==0 and all(struct.unpack_from("<qQ",dynamic,i)[0]!=1
             for i in range(0,len(dynamic),16)), "no DT_NEEDED dependency")
        for name,item in pins.items():
            actual,identity=read_pinned(item,{"object":1048576,"library":1048576,"disassembly":4194304,
                "program":131072,"build_result":65536}[name])
            need(actual==bodies[name] and identity==original_stats[name], "actual original changed after analysis")
        need(args.input_manifest.read_bytes()==input_raw, "input manifest changed after analysis")
        answer.update(status="PASS_READ_ONLY",object_sha256=sha(obj),library_sha256=sha(lib),
                      actual_text_sha256=sha(text),object_library_text_equal=True,whole_text_bytes=len(text),
                      input_manifest_sha256=args.input_manifest_sha256, original_pins=pins,
                      callee_saved="RBP balanced; RBX/R12-R15 absent from actual disassembly",
                      ABI_entry_bytes=78, DT_NEEDED=[],
                      pointer_boundary="Caller supplies mapped nonoverlapping borrowed buffers and actual lengths; stack review is not proof of Core buffer dominance or numeric/zero-write correctness.",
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
