"""Register the original seeds, disjoint replication seeds and update schedules."""
from hashlib import sha256
from lineage_source import wire,check
import sys

V6={"__init__":"e48c0b6136220a43e666e0616e415b365f4041f4ce1211846d9a144d7073bfed","contracts":"42be7b9d9f0e3afe86c5ad52c58d8d4b8a5ba8972846c0702fc1e42c3b62834f","values":"5b3d658ce921ec7e91778fa58507091257bba151eb773f515fdf0ad6097dedfb","cells":"e0b2f7dbf3f280ebf6618c68c60b7799bb945eaf76cc603b6bfcfc3d33de2024","learning":"602e4976ba819a102271b669ff9c1972a07054e832051a560c49ef068c18d470"}
ORIGINAL=(1103,1109,1117,1123,1129)
EXTRA=tuple(range(20003,20131))
MIX=(2,4,6)


def schedule(k):
    # Sorted old rows have indices 0..23, sorted arrivals have indices 24..31.
    check(k in MIX)
    return [[(k*r+i)%24 for i in range(k)]+[24+((8-k)*r+i)%8 for i in range(8-k)]
            for r in range(400)]


def plan():
    result={}
    for k in MIX:
        rows=schedule(k)
        check(all(len(set(row))==len(row)==8 and min(row)>=0 and max(row)<32 for row in rows))
        counts=[sum(i in row for row in rows) for i in range(32)]
        check(sum(counts[:24])==400*k and sum(counts)==3200)
        for group in (counts[:24],counts[24:]):
            check(max(group)-min(group)<=1)
        result[k]=dict(counts=counts,schedule=sha256(wire(rows)).hexdigest())
    return dict(pins=V6,original=ORIGINAL,replication=EXTRA,mix=result)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(plan()))
