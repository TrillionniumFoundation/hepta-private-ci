"""Compare the two upstream TSV files with the saved evidence. Optionally verify the managed JSON."""
from pathlib import Path
from fractions import Fraction as F
import json,base64,zlib,hashlib,sys

def need(x):
    if not x:raise ValueError('source projection')
def main():
    here=Path(__file__).resolve().parent;root=Path(sys.argv[1])
    def rows(name,sha,n,width):
        b=(root/name).read_bytes()
        need(hashlib.sha1(b'blob %d\0'%len(b)+b).hexdigest()==sha)
        table=[x.split('\t')for x in b.decode('ascii').splitlines()]
        need(len(table)==n and all(len(t)==width for t in table))
        return table
    data=rows('RUST_OUTPUT.tsv','95eb516f19b4d622b4d52355f6f3fd5b34dc6a33',54,74)
    prior=rows('PRIOR_RUST_OUTPUT.tsv','2e99e8e3ece287af37d013a1b269c14377f9372b',18,20)
    need((root/'INPUTS.json').read_bytes()==(here/'models531.json').read_bytes())
    compact=[]
    for row in data:
        index,case=map(int,row[:2]);old=prior[index]
        need(int(old[0])==index and case in (0,1,2))
        values=row[2:6];policy=list(map(int,row[6:10]))
        need(list(map(float,values))==([0.]*4 if case==2 else list(map(float,old[7:11]))))
        need(policy==[(1-int(x)if case==1 else int(x))for x in old[15:19]])
        compact.append([index,case,values,policy])
    need(compact==json.loads((here/'returns531.json').read_bytes()))
    if len(sys.argv)==3:
        raw=Path(sys.argv[2]).read_bytes()
        need(hashlib.sha256(raw).hexdigest()=='1006af4ab898f4bbb0d5b5100c208fed5d0578cf353007e8c625b231d9f06717')
        original=json.loads(raw)['comparisons']
        reduced=json.loads(zlib.decompress(base64.b64decode((here/'anchors531.b64').read_bytes().strip(),validate=True)))
        need([{k:x[k]for k in ('model_id','case','values','policy','value_upper','policy_upper')}for x in original]==reduced)
    print('TSV association checked for',len(compact),'rows')
if __name__=='__main__':main()
