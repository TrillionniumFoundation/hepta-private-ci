"""Derive a second native sampler with a training-only Unicode prefix trie."""
from pathlib import Path
from hashlib import sha256
import sys

ROOT=Path(__file__).resolve().parent
PIN="61efe8c03f6659632c8b35941560ca9ef89fb6b7cfc965b90e3a929b3378bd96"
WORK=42760768+21876*32


def source():
    data=(ROOT/"utf8_sample.hepta").read_bytes()
    if sha256(data).hexdigest()!=PIN:
        raise ValueError("base source")
    text=data.decode().replace("cell_utf8_sample_v1","cell_utf8_alphabet_v1")
    if text.count("42760768")!=5:
        raise ValueError("workspace")
    text=text.replace("42760768",str(WORK))
    def insert(key,addition):
        nonlocal text
        if text.count(key)!=1:
            raise ValueError(key)
        i=text.index(key)
        text=text[:i]+addition+"\n"+text[i:]
    insert("  update_rc:u64 = call(update_work,update_state,update_tail",'''  update_train:u64 = const() {"value":1}
  update_seen:u64 = call(update_work,update_y,update_train) {"function":"alphabet"}''')
    # Only non-stop symbols enter the trie. A valid STOP is possible only
    # at the root and following() leaves it there.
    insert("  advance_unit:u64 = const() {\"value\":8}\n  advance_ni:",'''  advance_cursor:u64 = call(advance_work,advance_y,advance_s) {"function":"cursor"}''')
    insert("  decide_t:u64 = call(decide_tail,decide_x)",'''  decide_cursor:u64 = call(decide_work,decide_x,decide_s) {"function":"cursor"}''')
    insert("  begin_placedzaddr:u64 = call(begin_work,begin_zaddr,begin_z)",'''  begin_cursor:u64 = const() {"value":1152}
  begin_clear:u64 = call(begin_work,begin_cursor,begin_z) {"function":"fp64_put"}''')
    # A literal request can score arbitrary valid bytes. For draws score
    # only observed edges. Zero-width entries are permitted only on masked symbols.
    i=text.index("  loop_p:u64 = call(loop_work,loop_mode,loop_state,loop_y")
    j=text.index("block lost()",i)
    text=text[:i]+'''  loop_z:u64 = const() {"value":0}
  loop_seen:u64 = call(loop_work,loop_y,loop_z) {"function":"alphabet"}
  loop_known:bool = compare.gt(loop_seen,loop_z)
  branch loop_known evaluate(loop_work,loop_mode,loop_out,loop_random,loop_state,loop_mask,loop_gate,loop_limit,loop_i,loop_sum,loop_y) store(loop_work,loop_mode,loop_out,loop_random,loop_state,loop_mask,loop_gate,loop_limit,loop_i,loop_sum)
block evaluate(evaluate_work:mutbuf,evaluate_mode:u64,evaluate_out:u64,evaluate_random:u64,evaluate_state:u64,evaluate_mask:u64,evaluate_gate:u64,evaluate_limit:u64,evaluate_i:u64,evaluate_sum:u64,evaluate_y:u64)
  evaluate_p:u64 = call(evaluate_work,evaluate_mode,evaluate_state,evaluate_y,evaluate_i,evaluate_gate,evaluate_mask) {"function":"probability"}
  evaluate_total:u64 = call(evaluate_sum,evaluate_p) {"function":"fp64_add"}
  evaluate_positive:bool = compare.gt(evaluate_total,evaluate_sum)
  branch evaluate_positive store(evaluate_work,evaluate_mode,evaluate_out,evaluate_random,evaluate_state,evaluate_mask,evaluate_gate,evaluate_limit,evaluate_i,evaluate_total) lost()
block store(store_work:mutbuf,store_mode:u64,store_out:u64,store_random:u64,store_state:u64,store_mask:u64,store_gate:u64,store_limit:u64,store_i:u64,store_total:u64)
  store_base:u64 = const() {"value":8192}
  store_unit:u64 = const() {"value":8}
  store_one:u64 = const() {"value":1}
  store_off:u64 = int.mul.wrap(store_i,store_unit)
  store_ptr:u64 = int.add.wrap(store_base,store_off)
  store_w:u64 = call(store_work,store_ptr,store_total) {"function":"fp64_put"}
  store_next:u64 = int.add.wrap(store_i,store_one)
  jump advance(store_work,store_mode,store_out,store_random,store_state,store_mask,store_gate,store_limit,store_next,store_total)
'''+text[j:]
    i=text.index("  validate_full:u64 = const()")
    j=text.index("  branch validate_ok sample(",i)
    text=text[:i]+'''  validate_zero:u64 = const() {"value":0}
  validate_above:bool = compare.gt(validate_total,validate_zero)
  validate_below:bool = compare.le(validate_total,validate_hi)
  validate_ok:bool = bool.and(validate_above,validate_below)
'''+text[j:]
    text=text.replace("  jump scan(sample_work","  sample_valid:bool = compare.lt(sample_target,sample_total)\n  branch sample_valid scan(sample_work").replace("sample_target,sample_z,sample_z)","sample_target,sample_z,sample_z) lost()")
    return text.rstrip()+"\n"+(ROOT/"utf8_alphabet.hepta").read_text()


if __name__=="__main__":
    sys.stdout.write(source())
