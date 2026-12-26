"""Prepare the public training block counts and a self-contained compute input."""
from collections import Counter
import json
from pathlib import Path
import sys
from room_data import TRAIN, check, digest, encode, training

def blocks(archive):
    rows = list(training(archive))
    items = []
    for (x,z,y),(a,b,c) in zip(rows[::2],rows[1::2]):
        # Fixed C order (8,2,2,8,2,2).
        items.append((32*(4*x+2*z+y)+4*a+2*b+c))
    check(len(items)==69*59,"pairs")
    return [sorted(Counter(items[i:i+59]).items()) for i in range(0,len(items),59)]

if __name__=="__main__":
    if len(sys.argv)==2:
        sys.stdout.buffer.write(encode(blocks(sys.argv[1])))
    else:
        template = Path(sys.argv[1]).read_text()
        data = json.loads(Path(sys.argv[2]).read_bytes())
        check(len(data)==69 and all(sum(v for k,v in block)==59 for block in data),"mass")
        tag = "INPUT = None"
        check(template.count(tag)==1,"template")
        source = template.replace(tag,"INPUT = "+encode(data).decode().strip())
        sys.stdout.buffer.write(source.encode())
