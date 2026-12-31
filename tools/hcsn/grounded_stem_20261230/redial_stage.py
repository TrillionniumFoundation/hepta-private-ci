"""Add only the post-ReDial loader and a checked HIA program to the STAR inference subset."""
from pathlib import Path
from hashlib import sha256
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import star_stage as st
PINS={"redial_serve.py":"4ada1cc6cd6ad6ea62ad7a26c0ee7eefdd04640d9fa1dc1324d507ca4cc79785","redial_bank_hia.py":"9cccd8f16d7c5a82a88d17a09e01cd1977943baca1b7712770180403bec8fb0a","redial_bank_hia.json":"83d4c1968f0fa6e7186a92d92d490033ab19d937b1d7deaa8f7330a3454d509b"}
def stage(host,out):
    data={k:(HERE/k).read_bytes() for k in PINS}
    st.need({k:sha256(v).hexdigest() for k,v in data.items()}==PINS)
    info=st.stage(host,out,True)
    folder=out/'tools/hcsn/grounded_stem_20261230'
    for k,v in data.items():
        with (folder/k).open('xb') as f:f.write(v)
    allowed=set()
    for f in out.rglob('*'):
        if f.is_file():
            allowed.add(str(f.relative_to(out)))
    st.need(len(allowed)==info['files']+len(data))
    st.need({Path(x).name for x in allowed if 'redial' in x}==set(PINS))
    info.update(files=len(allowed),bytes=info['bytes']+sum(map(len,data.values())),additional=PINS)
    return info
if __name__=='__main__':
    print(json.dumps(stage(*map(Path,sys.argv[1:])),sort_keys=True))
