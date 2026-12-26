"""Versioned local HIA head with a unique-maximum result or explicit abstention."""
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns

import numpy as np

from native_head import compile_head
from teachers import HERE, prefix, require

HELPER = "91e9242f838e6fe0174c5f60e86322dc013d13c897bdefab0b14a8d23dd5b3e2"
BOUND = 8*prefix.Q
ABSTAIN = 255


def marker(classes):
    require(type(classes) is int and classes in (15, 16), "actions")
    return b"HC1"+bytes([classes])


def source(classes):
    magic = int.from_bytes(marker(classes), "little")
    lib = (HERE.parent/"hia_online"/"diagonal.hepta").read_bytes()
    require(sha256(lib).hexdigest() == HELPER, "read helper")
    helper = "fn hr_read("+lib.decode().split("fn hr_read(", 1)[1].split("\nend\n", 1)[0]+"\nend\n"
    return (f"""hia-asm.v1 hepta.hia.program.v8 hepta_live_{classes}_v1
fn f0(input:readbuf,output:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(input:readbuf,output:mutbuf,scratch:mutbuf)
  size:usize = buffer.len(input)
  cap:usize = buffer.len(output)
  length:usize = const() {{"value":{69+260*classes}}}
  one:usize = const() {{"value":1}}
  correct:bool = compare.eq(size,length)
  room:bool = compare.eq(cap,one)
  fits:bool = bool.and(correct,room)
  branch fits parse(input,output) bad_shape()
block parse(hi:readbuf,ho:mutbuf)
  zero:usize = const() {{"value":0}}
  four:usize = const() {{"value":4}}
  head:u64 = call(hi,zero,four) {{"function":"hr_read"}}
  tag:u64 = const() {{"value":{magic}}}
  end:usize = const() {{"value":68}}
  bias:u8 = buffer.load(hi,end)
  needed:u8 = const() {{"value":1}}
  tagged:bool = compare.eq(head,tag)
  present:bool = compare.eq(bias,needed)
  accepted:bool = bool.and(tagged,present)
  start:usize = const() {{"value":69}}
  nul:u64 = const() {{"value":0}}
  tie:u64 = const() {{"value":255}}
  branch accepted dot(hi,ho,four,start,nul,nul,tie,nul) bad_header()
block dot(di:readbuf,do:mutbuf,xp:usize,wp:usize,lane:u64,best:u64,which:u64,sum0:u64)
  x:u8 = buffer.load(di,xp)
  bit:u64 = int.cast(x) {{"mode":"wrap"}}
  width:usize = const() {{"value":4}}
  raw:u64 = call(di,wp,width) {{"function":"hr_read"}}
  max:u64 = const() {{"value":268435456}}
  unit:u64 = const() {{"value":1}}
  binary:bool = compare.le(bit,unit)
  valid_w:bool = compare.le(raw,max)
  valid:bool = bool.and(binary,valid_w)
  weight:u64 = int.mul.wrap(bit,raw)
  sum1:u64 = int.add.wrap(sum0,weight)
  stride:usize = const() {{"value":1}}
  next_x:usize = int.add.wrap(xp,stride)
  next_w:usize = int.add.wrap(wp,width)
  branch valid advance(di,do,next_x,next_w,lane,best,which,sum1) bad_number()
block advance(ai:readbuf,ao:mutbuf,ax:usize,aw:usize,al:u64,ab:u64,ay:u64,score:u64)
  boundary:usize = const() {{"value":69}}
  done:bool = compare.eq(ax,boundary)
  branch done decide(ai,ao,aw,al,ab,ay,score) dot(ai,ao,ax,aw,al,ab,ay,score)
block decide(si:readbuf,so:mutbuf,sw:usize,sl:u64,sb:u64,sy:u64,sv:u64)
  beats:bool = compare.gt(sv,sb)
  branch beats move(si,so,sw,sl,sv,sl) ties(si,so,sw,sl,sb,sy,sv)
block ties(ti:readbuf,to:mutbuf,tw:usize,tl:u64,tb:u64,ty:u64,tv:u64)
  equal:bool = compare.eq(tv,tb)
  reject:u64 = const() {{"value":255}}
  branch equal move(ti,to,tw,tl,tb,reject) move(ti,to,tw,tl,tb,ty)
block move(mi:readbuf,mo:mutbuf,mw:usize,ml:u64,mb:u64,my:u64)
  one_more:u64 = const() {{"value":1}}
  next_lane:u64 = int.add.wrap(ml,one_more)
  count:u64 = const() {{"value":{classes}}}
  all_done:bool = compare.eq(next_lane,count)
  base:usize = const() {{"value":4}}
  init:u64 = const() {{"value":0}}
  branch all_done emit(mo,my) dot(mi,mo,base,mw,next_lane,mb,my,init)
block emit(buf:mutbuf,index:u64)
  at:usize = const() {{"value":0}}
  byte:u8 = int.cast(index) {{"mode":"wrap"}}
  _ = buffer.store(buf,at,byte)
  good:u32 = const() {{"value":0}}
  ret(good)
block bad_shape()
  err0:u32 = const() {{"value":100}}
  ret(err0)
block bad_header()
  err1:u32 = const() {{"value":101}}
  ret(err1)
block bad_number()
  err2:u32 = const() {{"value":102}}
  ret(err2)
end

"""+helper).encode()


def packet(x, weights, classes):
    require(x.shape == (65,) and x.dtype == np.int64 and x[-1] == 1 and ((x == 0) | (x == 1)).all(),
            "input")
    require(weights.shape == (classes, 65) and weights.dtype == np.int64 and
            ((weights >= -BOUND) & (weights <= BOUND)).all(), "head")
    return marker(classes)+x.astype(np.uint8).tobytes()+(weights+BOUND).astype("<u4").tobytes()


class Readout:
    def __init__(self, path, compiler, temp, classes):
        self.kernel, self.info = compile_head(path, compiler, temp, classes, generator=source)
        self.classes, self.calls, self.time_ns, self.ambiguous = classes, 0, 0, 0

    def decide(self, x, weights):
        start = perf_counter_ns()
        wire = packet(x, weights, self.classes)
        status, output = self.kernel.call(wire, 1)
        require(status == 0 and (output[0] < self.classes or output[0] == ABSTAIN), "native action")
        self.calls += 1
        self.time_ns += perf_counter_ns()-start
        self.ambiguous += int(output[0] == ABSTAIN)
        return None if output[0] == ABSTAIN else output[0]
