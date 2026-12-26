"""Replace the two four-byte loops only in the paired, hash-pinned HIA sources."""
from hashlib import sha256
from pathlib import Path

from limit_hia import ask,post,check,compile_head
from limit_native import build

PIN = {"ask":"3fab7faba3a686e9fb52087ecd5087153c0dfdbcc4700ce627cf7f9bb7259a87",
       "post":"9742a7e53dc9ed2c42adc2a73f66bb0e82775de01e37de409ada864fdacdb428"}


def specialize(fn):
    raw = fn()
    check(sha256(raw).hexdigest()==PIN[fn.__name__],"source changed")
    body,old = raw.decode().split("fn hr_read(")
    widths = [s.split(")")[0].split(",")[-1] for s in body.splitlines() if '"hr_read"' in s]
    check(widths==(["width"]*6+["stride"]*3 if fn==ask else ["width"]*11+["size4"]),"read widths")
    for k in set(widths):
        check(body.count(f'  {k}:usize = const() {{"value":4}}')==1,"four bytes")
    rd = """fn hr_read(input:readbuf,offset:usize,width:usize) -> (u64) effects(read,trap) entry(entry)
block entry(input:readbuf,offset:usize,width:usize)
  sum0:u64 = const() {"value":0}
"""
    wr = """fn write32(output:mutbuf,offset:usize,value:u64) -> (u32) effects(write,trap) entry(entry)
block entry(output:mutbuf,offset:usize,value:u64)
"""
    for i in range(4):
        header = f"""  plus{i}:usize = const() {{"value":{i}}}
  loc{i}:usize = int.add.wrap(offset,plus{i})
  sh{i}:u64 = const() {{"value":{8*i}}}
"""
        rd += header+f"""  octet{i}:u8 = buffer.load(input,loc{i})
  wide{i}:u64 = int.cast(octet{i}) {{"mode":"wrap"}}
  part{i}:u64 = int.shl.checked(wide{i},sh{i})
  sum{i+1}:u64 = bit.or(sum{i},part{i})
"""
        wr += header+f"""  lane{i}:u64 = int.shr.checked(value,sh{i})
  byte{i}:u8 = int.cast(lane{i}) {{"mode":"wrap"}}
  _ = buffer.store(output,loc{i},byte{i})
"""
    return (body+rd+'  ret(sum4)\nend\n\n'+wr+'  ok:u32 = const() {"value":0}\n  ret(ok)\nend\n').encode()


def fast(hia,compiler,d):
    code,meta = [],{}
    for fn in (ask,post):
        folder = d/("word_"+fn.__name__)
        folder.mkdir()
        model,meta[fn.__name__] = compile_head(hia,compiler,folder,1,generator=lambda _:specialize(fn))
        code.append(model)
    return tuple(code),meta
