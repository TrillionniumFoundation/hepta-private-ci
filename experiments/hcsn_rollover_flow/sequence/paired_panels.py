"""Score original and new panels with the very same in-memory checkpoint."""
import ast
import base64
import sys
import tempfile
import zlib
import json
import hashlib
from pathlib import Path
from sequence.fresh import D, NEW, MODULES, emit

START={"transfer":(101,1301),"quote":(211,1501),"root":(919,1701)}


def build(target,task):
    with tempfile.TemporaryDirectory() as tmp:
        name=Path(tmp)/"runner.py"
        emit(name,task)
        raw=name.read_text()
    call=ast.parse(raw).body[-1].value
    data=ast.literal_eval(call.args[1].args[0].args[0])
    names=ast.literal_eval(call.args[2])
    src=zlib.decompress(base64.b64decode(data)).decode()
    assert names[2:]==NEW
    old=json.loads((D/(task+".jsonl")).read_text().splitlines()[0])
    new=json.loads((D/("fresh_"+task+".jsonl")).read_text().splitlines()[0])
    assert new["source"]==old["source"]==hashlib.sha256(src.encode()).hexdigest()
    # Evaluation visits the 34 files only after dev selection. Emit a
    # checksum of the loaded best parameter vector so it can be distinguished
    # from another run with the same seed.
    def once(s,a,b):
        assert s.count(a)==1, a[:48]
        return s.replace(a,b)
    src=once(src,"vector<U> data[19];","vector<U> data[36];")
    a,b=START[task]
    src=once(src,f"seed={a}+rep*14",f"seed={b}+rep*14")
    if task=="root":
        src=once(src,"i<19;i++)avg+=metric(net,data[i])/17","i<36;i++)avg+=metric(net,data[i])/34")
    src=once(src,"net.init(best);",r'''net.init(best);
        unsigned long long digest=14695981039346656037ull;
        for(size_t t=0;t<best.size()*sizeof(float);t++){
            digest^=reinterpret_cast<const unsigned char*>(best.data())[t];
            digest*=1099511628211ull;
        }
        printf("],\"best_fnv\":\"%016llx\"",digest);''')
    src=once(src,r'printf("],\"first_ms',r'printf(",\"first_ms')
    raw=once(raw,repr(data),repr(base64.b64encode(zlib.compress(src.encode(),9))))
    raw=once(raw,repr(names),repr(names[:2]+MODULES+NEW))
    raw=once(raw,"if part>=2:", "if part>=19:")
    want=old["data"]+new["data"][2:]
    raw=once(raw,"    assert records[:2]==",f"    assert records=={want!r}\n    assert records[:2]==")
    ast.parse(raw)
    Path(target).write_text(raw)


if __name__=="__main__":
    build(*sys.argv[1:])
