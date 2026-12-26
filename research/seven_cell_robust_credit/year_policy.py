"""Cold per-series policy. No future or order file. Consume only the delayed public channel."""
import ctypes as ct
import json
import os
from pathlib import Path
import sys
from forest_live import NativeForest
from pair_peer import image
from sense_prepare import HERE,check,digest,pin
from stack_live import Stack
from year_data import LOCK,STACK,History,group,price

EXPORT = "6b5328c381f08f3e43eb73ebeed7951b6ca39b2575bd6161e30f4334ccaf9659"


def kernel(folder,owned):
    check(digest(HERE/"year_kernel.json")==LOCK,"lock")
    item = json.loads((HERE/"year_kernel.json").read_bytes())["artifacts"]["year_cells"]
    check(digest(HERE/"year_cells.hepta")==item["source_sha256"],"source")
    fn = image(folder/"year_cells.so",item,"year_credit",owned)
    fn.argtypes = [ct.c_uint64]*3
    return fn


def prefix(folder):
    check(digest(HERE/"year_export.json")==EXPORT,"export")
    spec = json.loads((HERE/"year_export.json").read_bytes())
    check(digest(HERE/"year_validate.json")==spec["B"],"selection")
    decisions = json.loads((HERE/"year_validate.json").read_bytes())["decisions"]
    check(digest(folder/"year_prefix")==spec["prefix"],"initial")
    return spec,decisions,json.loads((folder/"year_prefix").read_bytes())


class Head:
    def __init__(self,api,path,identity):
        self.fn = api.buffers["forest"]
        self.data = path.read_bytes()
        check(pin(self.data)==identity,"model")
        self.raw = ct.create_string_buffer(self.data,len(self.data))

    evaluate = NativeForest.evaluate


def choose(history,past,name):
    x = history.snapshot(past)
    if name=="raw":
        return x[:15]
    check(name in ("slow","dual"),"name")
    common = x[:3]+[abs(v-128) for v in x[:3]]+[min(len(past),64)]
    return common+(x[-8:] if name=="dual" else [0]*4+x[-4:])


def serve(folder,stack,objects,index):
    spec,decisions,series = prefix(folder)
    i,past,s = series[index]
    n = len(past)
    name = decisions[group(n)]["selected"]
    api = Stack(stack)
    owned = []
    try:
        check(api.lock==spec["stack"]==STACK,"ABI")
        fn = kernel(objects,owned)
        vote = Head(api,folder/("year_tree_"+name),spec["models"][name])
        h = History(s,api.f["temporal_q24"])
        for t in range(4,n-1):
            h.update(price(*past[t-1:t+2],s,fn),t)
        for j in range(5):
            if j:
                frame = json.loads(sys.stdin.buffer.readline(128))
                check(len(frame)==3 and frame[:2]==[i,j-1] and type(frame[2]) is int and
                      abs(frame[2])<=1<<50,"lag")
                past.append(frame[2])
                h.update(price(*past[-3:],s,fn),len(past)-2)
            q,buy = vote.evaluate(choose(h,past,name))
            check(buy==int(q>0),"sign")
            print(json.dumps([i,j,past[-1],buy]),flush=True)
        check(not sys.stdin.buffer.read(1) and vote.raw.raw==vote.data,"complete")
    finally:
        api.close()
        for fd in owned:
            os.close(fd)


if __name__=="__main__":
    serve(*map(Path,sys.argv[1:4]),int(sys.argv[4]))
