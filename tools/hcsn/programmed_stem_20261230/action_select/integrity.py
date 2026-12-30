"""Independent per-frame checksum audit. No evaluation decisions depend on the result."""
import argparse,gzip,struct,json
from decode import prefixes
from fetch import check

def table():
    vals=[]
    for n in range(256):
        for _ in range(8):
            n=(n>>1)^(0x82F63B78 if n&1 else 0)
        vals.append(n)
    return tuple(vals)

def crc(payload,tab=table()):
    x=0xffffffff
    for y in payload:
        x=(x>>8)^tab[(x^y)&255]
    return x^0xffffffff

def match(payload,b):
    x=crc(payload)
    y=(((x>>15)|(x<<17))+0xa282ead8)&0xffffffff
    check(b==struct.pack("<I",y),"TFRecord CRC32C")

def audit(root,split):
    check(crc(b"123456789")==0xe3069283,"CRC32C implementation")
    results=[]
    for path,meta in prefixes(root,split):
        total=0
        with gzip.open(path,"rb") as stream:
            while True:
                try:
                    h=stream.read(12)
                    if not h:
                        break
                    match(h[:8],h[8:])
                    n=struct.unpack_from("<Q",h)[0]
                    check(0<n<256*(1<<20),"size")
                    body=stream.read(n)
                    check(len(body)==n,"short payload")
                    tail=stream.read(4)
                    match(body,tail)
                    total+=n+16
                    meta["complete"]+=1
                except EOFError:
                    break
        meta["verified_bytes"]=total
        results.append(meta)
    return results

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root")
    p.add_argument("split",choices=("dev","hold"))
    a=p.parse_args()
    print(json.dumps(audit(a.root,a.split),indent=2))
