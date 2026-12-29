from pathlib import Path
import json,struct
from whole107 import raw,load,inputs,root,split,wire,digest
import peer
def main():
    d=Path.cwd()
    out={}
    windows=[]
    for i,w in enumerate([raw[1542:3084],load()]):
        hi,lo=split(w,7)
        b=root(w,hi,lo,7,1)
        out[digest(b)]=[b.hex(),hi.hex(),lo.hex()]
        windows.append(digest(b))
    for n,t in [('seed',out),('window',dict(roots=windows,cases=inputs()))]:
        p=d/(n+'.json')
        with p.open('xb')as f:f.write(wire(t))
if __name__=='__main__':main()
