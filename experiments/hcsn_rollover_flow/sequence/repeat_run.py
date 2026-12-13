"""Two 800-update fits in one executable. Compare the actual selected FP32 arrays."""
from pathlib import Path
from hashlib import sha256
import base64
import ast
import sys
import tempfile
import zlib
from sequence import ordered,paired_panels

SCHEDULE=[(x,y) for x in ("transfer","quote","root") for y in ("atomic","fixed")]


def build(task,method):
    assert (task,method) in SCHEDULE
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/"fit.py"
        (ordered.build if method=="fixed" else paired_panels.build)(f,task)
        raw=f.read_text()
    stmt=ast.parse(raw).body[-1]
    args=stmt.value.args
    code=zlib.decompress(base64.b64decode(ast.literal_eval(args[1].args[0].args[0]))).decode()
    steps=ast.literal_eval(args[3])
    steps[:2]=[800,1]
    code="#include <cstring>\n"+code
    replace=ordered.once
    code=replace(code,"    for(int rep=0;rep<count;rep++)",r'''    vector<vector<float>> reference(15);
    for(int trial=0;trial<2;trial++)
    for(int rep=0;rep<count;rep++)''')
    code=replace(code,"        net.init(best);",r'''        if(trial==0)reference[mode]=best;
        if(reference[mode].size()!=best.size())return 13;
        int different=0;
        double max_error=0;
        for(size_t t=0;t<best.size();t++){
            if(!std::isfinite(best[t]))return 14;
            different+=std::memcmp(&best[t],&reference[mode][t],sizeof(float))!=0;
            max_error=std::max(max_error,std::abs(double(best[t])-reference[mode][t]));
        }
        net.init(best);''')
    code=replace(code,r'''printf("],\"best_fnv\":\"%016llx\"",digest);''',
                 r'''printf("],\"trial\":%d,\"changed_words\":%d,\"max_error\":%.9g,\"best_fnv\":\"%016llx\"",trial,different,max_error,digest);''')
    return raw[:stmt.col_offset+sum(len(x) for x in raw.splitlines(keepends=True)[:stmt.lineno-1])],[
        ast.literal_eval(args[0].args[0].args[0]),
        base64.b64encode(zlib.compress(code.encode(),9)),ast.literal_eval(args[2]),steps],sha256(code.encode()).hexdigest()


def bundle(selection):
    # Retain table bytes once per family. No data, weights or GPU binaries included.
    items=[]
    for task,method in selection:
        pre,(table,code,names,config),digest=build(task,method)
        if method=="atomic":
            items.append(pre+f"table=zlib.decompress(base64.b64decode({table!r}))\n")
            prev=table
        else:
            assert table==prev
        items.append(f"run(table,zlib.decompress(base64.b64decode({code!r})),{names!r},{config!r})\n")
    text="\n".join(items)
    ast.parse(text)
    return text


if __name__=="__main__":
    Path(sys.argv[1]).write_text(bundle(SCHEDULE))
