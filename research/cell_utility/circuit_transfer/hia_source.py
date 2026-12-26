"""Specialize the repository's HIA v8 sparse readout for 2 or 8 outputs."""
from pathlib import Path

from corpus import digest

ROOT = Path(__file__).resolve().parent.parent / "hia_online"
DIM = 2136
MAX_FRAME = 1 << 20
Q = 1 << 24


def tag(lanes):
    if lanes not in (2, 8):
        raise ValueError("profile")
    return b"BFC" + bytes([48+lanes])


def generate(lanes):
    magic = int.from_bytes(tag(lanes), "little")
    prefix = (ROOT/"sparse.hepta").read_bytes()
    common = (ROOT/"diagonal.hepta").read_bytes()
    if digest(prefix) != "ab76a66c6e12c76eab4e2863dad8b359109f2bc45a90707d465ee120d14cd373":
        raise ValueError("sparse source drift")
    if digest(common) != "91e9242f838e6fe0174c5f60e86322dc013d13c897bdefab0b14a8d23dd5b3e2":
        raise ValueError("helper source drift")
    head, original = prefix.decode().split("  branch accepted dot(")
    head = (head.replace("hepta_research_sparse_context_v1", f"hepta_bfcl_{lanes}_v1")
            .replace("827347784", str(magic)).replace("3649", str(DIM))
            .replace("3648", str(DIM-1)).replace("324", str(DIM))
            .replace("29208", str(16+4*lanes*DIM)).replace(
                "  space:usize = int.mul.wrap(rows,width)",
                f'  out_bytes:usize = const() {{"value":{8*lanes}}}\n'
                '  space:usize = int.mul.wrap(rows,out_bytes)'))
    tail = "block finish()" + original.split("block finish()", 1)[1]
    helpers = "fn hr_read(" + common.decode().split("fn hr_read(", 1)[1]

    def names(base, suffix=""):
        return ",".join(f"{base}{j}{suffix}" for j in range(lanes))

    zeros = ",".join(["z"]*lanes)
    lines = [
        f"  branch accepted dot(ri,ro,rs,p0,q0,{zeros}) bad_entry()",
        f"block dot(di:readbuf,dout:mutbuf,ds:usize,dp:usize,dq:usize,{names('acc', ':u64')})",
        '  four_b:usize = const() {"value":4}',
        '  eight_b:usize = const() {"value":8}',
        f'  pitch:usize = const() {{"value":{4*lanes}}}',
        '  raw_index:u64 = call(di,dp,four_b) {"function":"hr_read"}',
        '  idx:usize = int.cast(raw_index) {"mode":"wrap"}',
        "  start_w:usize = int.mul.wrap(idx,pitch)",
        "  xv:usize = int.add.wrap(dp,four_b)",
        '  raw_x:u64 = call(di,xv,four_b) {"function":"hr_read"}',
        '  x_shift:u64 = const() {"value":16777216}',
        '  w_shift:u64 = const() {"value":134217728}',
        "  feature:u64 = int.sub.wrap(raw_x,x_shift)"]
    for j in range(lanes):
        lines.extend([
            f'  off{j}:usize = const() {{"value":{16+4*j}}}',
            f"  ptr{j}:usize = int.add.wrap(start_w,off{j})",
            f'  bits{j}:u64 = call(di,ptr{j},four_b) {{"function":"hr_read"}}',
            f"  coef{j}:u64 = int.sub.wrap(bits{j},w_shift)",
            f"  term{j}:u64 = int.mul.wrap(coef{j},feature)",
            f"  sum{j}:u64 = int.add.wrap(acc{j},term{j})"])
    add = names("sum")
    lines.extend([
        "  dn:usize = int.add.wrap(dp,eight_b)",
        f'  marker:u64 = const() {{"value":{DIM-1}}}',
        "  terminal:bool = compare.eq(raw_index,marker)",
        f"  branch terminal save(di,dout,ds,dn,dq,{add}) dot(di,dout,ds,dn,dq,{add})",
        f"block save(ti:readbuf,to:mutbuf,ts:usize,tp:usize,tq:usize,{names('res', ':u64')})",
        '  half:u64 = const() {"value":32}',
        '  step4:usize = const() {"value":4}'])
    for j in range(lanes):
        pos = "tq" if j == 0 else f"q{2*j}"
        lines.extend([
            f'  val{j}:u64 = call(res{j}) {{"function":"truncate"}}',
            f"  hi{j}:u64 = int.shr.checked(val{j},half)",
            f"  q{2*j+1}:usize = int.add.wrap({pos},step4)",
            f"  q{2*j+2}:usize = int.add.wrap(q{2*j+1},step4)",
            f'  putl{j}:u32 = call(to,{pos},val{j}) {{"function":"write32"}}',
            f'  puth{j}:u32 = call(to,q{2*j+1},hi{j}) {{"function":"write32"}}'])
    blank = ",".join(["empty"]*lanes)
    lines.extend([
        '  empty:u64 = const() {"value":0}',
        "  done:bool = compare.eq(tp,ts)",
        f"  branch done finish() dot(ti,to,ts,tp,q{2*lanes},{blank})"])
    return (head + "\n".join(lines) + "\n" + tail + "\n" + helpers).encode()
