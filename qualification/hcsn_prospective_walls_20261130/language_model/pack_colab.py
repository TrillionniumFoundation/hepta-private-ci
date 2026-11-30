"""Preserve every model/endpoint while replacing embedded corpus with verified fetch."""
import argparse
import hashlib
from pathlib import Path

def main():
    p=argparse.ArgumentParser();p.add_argument("bundle",type=Path);p.add_argument("out",type=Path);a=p.parse_args()
    src=a.bundle.read_text()
    begin=src.index("\nPACKED_CORPUS=")
    end=src.index("\nTERMINAL_FEATURES=",begin)
    src=src[:begin]+src[end:]
    old="    raw=zlib.decompress(base64.b85decode(PACKED_CORPUS))"
    assert src.count(old)==1
    src=src.replace(old,'''    from urllib.request import urlopen
    path=root/"tinyshakespeare-86c4e6aa.txt"
    if path.is_file():
        raw=path.read_bytes()
    else:
        url="https://raw.githubusercontent.com/karpathy/char-rnn/master/data/tinyshakespeare/input.txt"
        with urlopen(url,timeout=45) as stream:
            raw=stream.read(1115395)
        assert len(raw)==1115394 and hashlib.sha256(raw).hexdigest()==CORPUS_HASH
        path.write_bytes(raw)''')
    compile(src,str(a.out),"exec")
    a.out.write_text(src)
    print(len(src.encode()),hashlib.sha256(src.encode()).hexdigest())

if __name__=="__main__":main()
