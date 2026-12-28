"""Inspect historical IDs and the dev split using independently pinned originals."""
from pathlib import Path
from hashlib import sha256
from urllib.request import urlopen
import sys
import _duckdb as duckdb
from lineage_source import check,wire

PIN=[
 ("princeton-nlp","aa2db68940196b6b59ae3f577faa0c25157bdd50","test",424559,"f8e057a7a3d070a25e48995424bbd77c516ef65f0e6da104d11694b11afce36e"),
 ("SWE-bench","ad2914771cfff8af0ce730f04df6b74991ae4631","test",421749,"2e711cbfa2fe7e19b81d6fd4b6353eee7b77c29683099877bf8870e8fba4ba14"),
 ("SWE-bench","4e6662d51c48e475f7f346e4fa09a6f8b31fcaa5","dev",3220440,"714f4b815680608168d620c87c6b3420b3d4690d6656fc85b1da6511bfb55931")]


def run(folder):
    folder.mkdir(exist_ok=True)
    out=[]
    for org,rev,split,size,pin in PIN:
        f=folder/(pin+".parquet")
        if not f.exists():
            url=f"https://huggingface.co/datasets/{org}/SWE-bench_Multimodal/resolve/{rev}/data/{split}-00000-of-00001.parquet"
            with urlopen(url,timeout=45) as r:
                data=r.read(size+1)
            check(len(data)==size and sha256(data).hexdigest()==pin)
            with f.open("xb") as w:
                w.write(data)
        check(f.stat().st_size==size and sha256(f.read_bytes()).hexdigest()==pin)
        with duckdb.connect(config={"threads":1,"allow_unsigned_extensions":False}) as c:
            labels=sorted(x[0] for x in c.execute("SELECT instance_id FROM read_parquet(?)",[str(f)]).fetchall())
        check(len(set(labels))==len(labels))
        out.append(labels)
    return out


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]))))
