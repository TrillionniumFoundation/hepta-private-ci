"""Only the evaluator may fetch these public score objects before predictions are fixed."""
from hashlib import sha1,sha256
from pathlib import Path
import json,sys
from urllib.request import Request,urlopen
from concurrent.futures import ThreadPoolExecutor
from lineage_source import check,digest,wire

REPO="scaleapi/SWE-bench_Pro-os"
REF="66f92766bba642462d4bbe5479e83f91f9211862"
OBJECTS=[["claude-45sonnet-10132025/eval_results.json",75090,"d6c6745b1c8af5c2dcd161cbd51780b3f165c950"],["claude-4sonnet-10132025/eval_results.json",57531,"c0e7ac5bf163c3ae78b1447ea14c461b59890b8d"],["claude-opus-4-1-paper/eval_results.json",92098,"4b9fb50be589e301d2e9127b3055d8be68e110a7"],["claude-sonnet-4-paper/eval_results.json",68060,"a24f932be736fce4e5e92dc3c65d4368a1ab7313"],["gemini-2-5-pro-preview-paper/eval_results.json",99149,"61aea6c8b9ebd74612c4570ba47d7b59cb360823"],["gpt-4o-paper/eval_results.json",63991,"691604c956888a1523c4396f60d6037d4c4b7cfd"],["gpt-5-250-turns-10132025/eval_results.json",75068,"ea9732062f06460bd114d6e13c1740720f597e64"],["gptoss-paper/eval_results.json",75088,"7788511cbfcdaccaf0a82505b8c9b454dc92b2e2"],["kimi-k2-instruct-10132025/eval_results.json",75080,"5f4966dd871c3b5ec5a3d20880b39dc2fdfb99a9"]]
PRIMARY=[2,3,4,5,7]
EXTRA=[0,1,6,8]


def obtain(folder):
    folder.mkdir(exist_ok=True)
    def one(row):
        name,n,h=row
        path=folder/h
        if path.exists():
            raw=path.read_bytes()
        else:
            url=f"https://raw.githubusercontent.com/{REPO}/{REF}/traj/{name}"
            with urlopen(Request(url,headers={"User-Agent":"HeptaResearchData"}),timeout=50) as r:
                raw=r.read(n+1)
        check(len(raw)==n and sha1(f"blob {n}\0".encode()+raw).hexdigest()==h)
        if not path.exists():
            with path.open("xb") as fd:fd.write(raw)
        return sha256(raw).hexdigest()
    with ThreadPoolExecutor(3) as pool:
        return list(pool.map(one,OBJECTS))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(obtain(Path(sys.argv[1]))))
