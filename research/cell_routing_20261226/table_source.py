"""Synthesize two named variations from the pinned, tested native voting program."""
from prefix import HERE, require

LOAD = """fn load32(source:readbuf,at:usize) -> (u64) effects(read,trap) entry(begin)
block begin(source:readbuf,at:usize)
  one:usize = const() {"value":1}
  a1:usize = int.add.wrap(at,one)
  a2:usize = int.add.wrap(a1,one)
  a3:usize = int.add.wrap(a2,one)
  b0:u8 = buffer.load(source,at)
  b1:u8 = buffer.load(source,a1)
  b2:u8 = buffer.load(source,a2)
  b3:u8 = buffer.load(source,a3)
  x0:u64 = int.cast(b0) {"mode":"wrap"}
  x1:u64 = int.cast(b1) {"mode":"wrap"}
  x2:u64 = int.cast(b2) {"mode":"wrap"}
  x3:u64 = int.cast(b3) {"mode":"wrap"}
  s1:u64 = const() {"value":8}
  s2:u64 = const() {"value":16}
  s3:u64 = const() {"value":24}
  t1:u64 = int.shl.checked(x1,s1)
  t2:u64 = int.shl.checked(x2,s2)
  t3:u64 = int.shl.checked(x3,s3)
  low:u64 = bit.or(x0,t1)
  high:u64 = bit.or(t2,t3)
  result:u64 = bit.or(low,high)
  ret(result)
end
"""

LOOKUP = """fn dot(input:readbuf,weights:usize,features:usize) -> (u64) effects(read,trap) entry(start)
block start(input:readbuf,weights:usize,features:usize)
  step:usize = const() {"value":1024}
  end:usize = int.add.wrap(weights,step)
  zero:u64 = const() {"value":0}
  jump block_sum(input,weights,features,end,zero)
block block_sum(si:readbuf,sp:usize,sx:usize,se:usize,sv:u64)
  pattern:u8 = buffer.load(si,sx)
  scale:usize = const() {"value":4}
  code:usize = int.cast(pattern) {"mode":"wrap"}
  offset:usize = int.mul.wrap(code,scale)
  index:usize = int.add.wrap(sp,offset)
  word:u64 = call(si,index) {"function":"load32"}
  value:u64 = int.add.wrap(sv,word)
  stride:usize = const() {"value":64}
  one:usize = const() {"value":1}
  w:usize = int.add.wrap(sp,stride)
  x:usize = int.add.wrap(sx,one)
  done:bool = compare.eq(w,se)
  branch done final(value) block_sum(si,w,x,se,value)
block final(v:u64)
  ret(v)
end

"""


def generate(table):
    source = (HERE/"vote.hepta").read_text()
    require(source.count("fn load32(") == source.count("fn dot(") == 1, "base")
    body = source.split("fn load32(")[0].replace(
        "fixed_order_committee_v1", "table_committee_v1" if table else "direct_word_v1")
    if table:
        body = body.split("fn dot(")[0]
        for before, after, n in [('{"value":64}', '{"value":16}', 4),
                                 ('{"value":260}', '{"value":1024}', 2),
                                 ('{"value":268435456}', '{"value":1073741824}', 1),
                                 ('high:u8 = const() {"value":1}',
                                  'high:u8 = const() {"value":15}', 1)]:
            require(body.count(before) == n, "base layout")
            body = body.replace(before, after)
        body += LOOKUP
    return (body+LOAD).encode()

def cpp_table():
    base = (HERE/"vote_reference.cc").read_text()
    require(base.count("std::int64_t value =") == 1 and base.count("if (value > top)") == 1,
            "C++ reference")
    prefix = base[:base.index("                std::int64_t value =")]
    prefix = (prefix.replace("vote_reference(", "table_reference(")
              .replace("260", "1024").replace("width*64", "width*16")
              .replace("2*bound", "8*bound").replace("input[a] > 1", "input[a] > 15"))
    read = """                std::int64_t value = 0;
                for (unsigned part=0; part<16; ++part) {
                    value += read_word(model+64*part+4*order[16*k+part]);
                }
"""
    return prefix+read+base[base.index("                if (value > top)"):]
