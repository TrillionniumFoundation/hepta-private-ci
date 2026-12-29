"""Expand the independent output columns of the existing local HIA reduction.

Every chain still visits 144 rows in increasing order. Any remainder uses
the frozen one-column blocks. No assumptions about symmetry or zero padding.
"""
from hashlib import sha256
from hia_lower import E2, ROOT, check

WIDTHS = (1,2,4,6,8,12)


def fragment(width):
    check(type(width) is int and width in WIDTHS,"tile")
    data = (ROOT/"e2_shard.hepta").read_bytes()
    check(sha256(data).hexdigest()==E2,"fragment pin")
    if width==1:
        return data
    text = data.decode()
    lo = text.index("block inner(")
    hi = text.index("\nend\nfn combine(",lo)
    scalar = text[lo:hi].replace("inner","remainder")
    check(scalar.count("remainder(")==2 and 43%width,"scalar fallback")
    lanes = range(width)
    lines = []
    def emit(s):
        lines.append("  "+s)
    def block(name,*params):
        types = {"src":"readbuf","work":"mutbuf"}
        items = ",".join(name+"_"+k+":"+types.get(k,"u64") for k in ("src","work","i","j",*params))
        lines.append(f"block {name}({items})")
    def con(var,v):
        emit(f'{var}:u64 = const() {{"value":{v}}}')
    def call(var,fn,*xs):
        emit(f'{var}:u64 = call({",".join(xs)}) {{"function":"{fn}"}}')
    def add(v,x,y):
        emit(f"{v}:u64 = int.add.wrap({x},{y})")
    block("inner")
    con("inner_zero",0)
    con("inner_first",8)
    con("inner_bound",8*(43-width))
    emit("inner_fit:bool = compare.le(inner_j,inner_bound)")
    args = "inner_src,inner_work,inner_i,inner_j"
    emit(f"branch inner_fit tiled({args},inner_first"+",inner_zero"*width+f") remainder({args})")
    block("tiled","pos",*(f"acc{r}" for r in lanes))
    call("tiled_p","fp64_read","tiled_src","tiled_pos")
    con("tiled_step",8)
    add("tiled_x","tiled_pos","tiled_step")
    add("tiled_left","tiled_x","tiled_i")
    call("tiled_a","fp64_read","tiled_src","tiled_left")
    add("tiled_start","tiled_x","tiled_j")
    for r in lanes:
        con(f"tiled_off{r}",8*r)
        add(f"tiled_right{r}","tiled_start",f"tiled_off{r}")
        call(f"tiled_b{r}","fp64_read","tiled_src",f"tiled_right{r}")
        call(f"tiled_ab{r}","fp64_mul","tiled_a",f"tiled_b{r}")
        call(f"tiled_value{r}","fp64_mul","tiled_p",f"tiled_ab{r}")
        call(f"tiled_sum{r}","signed_sum",f"tiled_acc{r}",f"tiled_value{r}")
    con("tiled_pitch",44*8)
    add("tiled_next","tiled_pos","tiled_pitch")
    con("tiled_last",144*44*8+8)
    emit("tiled_go:bool = compare.lt(tiled_next,tiled_last)")
    args = "tiled_src,tiled_work,tiled_i,tiled_j"
    totals = ",".join(f"tiled_sum{r}" for r in lanes)
    emit(f"branch tiled_go tiled({args},tiled_next,{totals}) commit({args},{totals})")
    block("commit",*(f"v{r}" for r in lanes))
    con("commit_width",43)
    emit("commit_row:u64 = int.mul.wrap(commit_i,commit_width)")
    add("commit_base","commit_row","commit_j")
    for r in lanes:
        con(f"commit_off{r}",8*r)
        add(f"commit_pos{r}","commit_base",f"commit_off{r}")
        call(f"commit_ok{r}","fp64_put","commit_work",f"commit_pos{r}",f"commit_v{r}")
    con("commit_stride",width*8)
    add("commit_nj","commit_j","commit_stride")
    emit("jump inner(commit_src,commit_work,commit_i,commit_nj)")
    return (text[:lo]+"\n".join(lines)+"\n"+scalar+text[hi:]).encode()


if __name__=="__main__":
    import sys
    sys.stdout.buffer.write(fragment(int(sys.argv[1])))
