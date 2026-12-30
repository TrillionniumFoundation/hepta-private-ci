"""Generate explicit scalar HIA source; no compilation or native execution."""
from pathlib import Path
ROOT = Path(__file__).resolve().parent
MAX64 = (1 << 64) - 1
ROW_TAG = 0x5257000000000000
ROW_MASK = (1 << 46) - 1
GROUP_TAG = 0x4752000000000000
GROUP_MASK = (1 << 26) - 1
parts = ["hia-asm.v1 hepta.hia.program.v8 price_group_quality",
         "exports(price_row_first,price_row_finish,price_group_begin,price_group_add,price_quality_decide)"]

def function(name, params, body, returns="u64", effects="trap"):
    typed = ",".join(f"{x}:u64" for x in params)
    parts.append(f"fn {name}({typed}) -> ({returns}) effects({effects}) entry(entry)\n" + body.strip() + "\nend")

def constants(prefix, values):
    return "\n".join(f'  {prefix}{name}:u64 = const() {{"value":{value}}}' for name, value in values.items())

def row_decode(prefix, name):
    out = [constants(prefix, {"m32":(1<<32)-1,"m15":15,"m31":31,"one":1,"zero":0,"s32":32,"s36":36,"s40":40,"s45":45,"headmask":MAX64 ^ ROW_MASK,"tag":ROW_TAG})]
    out += [f"  {prefix}header:u64 = bit.and({name},{prefix}headmask)", f"  {prefix}header_ok:bool = compare.eq({prefix}header,{prefix}tag)", f"  {prefix}bits:u64 = bit.and({name},{prefix}m32)"]
    for field,shift,mask in [("winner","s32","m15"),("label","s36","m15"),("n","s40","m31"),("pending","s45","one")]:
        out += [f"  {prefix}{field}_shifted:u64 = int.shr.checked({name},{prefix}{shift})",f"  {prefix}{field}:u64 = bit.and({prefix}{field}_shifted,{prefix}{mask})"]
    return "\n".join(out)

def group_decode(prefix, name):
    out = [constants(prefix, {"m127":127,"m31":31,"s7":7,"s14":14,"s21":21,"headmask":MAX64 ^ GROUP_MASK,"tag":GROUP_TAG})]
    out += [f"  {prefix}header:u64 = bit.and({name},{prefix}headmask)",f"  {prefix}header_ok:bool = compare.eq({prefix}header,{prefix}tag)",f"  {prefix}seen:u64 = bit.and({name},{prefix}m127)"]
    for field,shift,mask in [("correct","s7","m127"),("rows","s14","m127"),("n","s21","m31")]:
        out += [f"  {prefix}{field}_shifted:u64 = int.shr.checked({name},{prefix}{shift})",f"  {prefix}{field}:u64 = bit.and({prefix}{field}_shifted,{prefix}{mask})"]
    return "\n".join(out)

function("price_fp32_finite", ["bits"], """
block entry(bits:u64)
  m32:u64 = const() {"value":4294967295}
  magnitude_mask:u64 = const() {"value":2147483647}
  infinity:u64 = const() {"value":2139095040}
  width_ok:bool = compare.le(bits,m32)
  magnitude:u64 = bit.and(bits,magnitude_mask)
  finite:bool = compare.lt(magnitude,infinity)
  valid:bool = bool.and(width_ok,finite)
  ret(valid)
""", returns="bool", effects="")
function("price_fp32_gt", ["left","right"], """
block entry(left:u64,right:u64)
  left_finite:bool = call(left) {"function":"price_fp32_finite"}
  right_finite:bool = call(right) {"function":"price_fp32_finite"}
  both_finite:bool = bool.and(left_finite,right_finite)
  sign_mask:u64 = const() {"value":2147483648}
  magnitude_mask:u64 = const() {"value":2147483647}
  zero:u64 = const() {"value":0}
  left_sign:u64 = bit.and(left,sign_mask)
  right_sign:u64 = bit.and(right,sign_mask)
  same_sign:bool = compare.eq(left_sign,right_sign)
  left_positive:bool = compare.eq(left_sign,zero)
  right_negative:bool = compare.ne(right_sign,zero)
  opposite_better:bool = bool.and(left_positive,right_negative)
  positive_better:bool = compare.gt(left,right)
  negative_better:bool = compare.lt(left,right)
  same_better:bool = select(left_positive,positive_better,negative_better)
  ordered:bool = select(same_sign,same_better,opposite_better)
  left_magnitude:u64 = bit.and(left,magnitude_mask)
  right_magnitude:u64 = bit.and(right,magnitude_mask)
  left_zero:bool = compare.eq(left_magnitude,zero)
  right_zero:bool = compare.eq(right_magnitude,zero)
  both_zero:bool = bool.and(left_zero,right_zero)
  nonzero_pair:bool = bool.not(both_zero)
  numeric_greater:bool = bool.and(ordered,nonzero_pair)
  valid_greater:bool = bool.and(both_finite,numeric_greater)
  ret(valid_greater)
""", returns="bool", effects="")
function("price_row_valid", ["state"], f"""
block entry(state:u64)
{row_decode("v_","state")}
{constants("v_",{"two":2,"eight":8,"sixteen":16})}
  v_n_min:bool = compare.ge(v_n,v_two)
  v_n_max:bool = compare.le(v_n,v_sixteen)
  v_n_ok:bool = bool.and(v_n_min,v_n_max)
  v_label_ok:bool = compare.lt(v_label,v_n)
  v_winner_ok:bool = compare.lt(v_winner,v_n)
  v_finite:bool = call(v_bits) {{"function":"price_fp32_finite"}}
  v_done:bool = compare.eq(v_pending,v_zero)
  v_large:bool = compare.gt(v_n,v_eight)
  v_first_winner:bool = compare.lt(v_winner,v_eight)
  v_pending_ok:bool = bool.and(v_large,v_first_winner)
  v_stage_ok:bool = bool.or(v_done,v_pending_ok)
  v_dimensions:bool = bool.and(v_n_ok,v_label_ok)
  v_payload:bool = bool.and(v_winner_ok,v_finite)
  v_domain:bool = bool.and(v_dimensions,v_payload)
  v_shape:bool = bool.and(v_header_ok,v_stage_ok)
  v_valid:bool = bool.and(v_domain,v_shape)
  ret(v_valid)
""", returns="bool")
function("price_group_valid", ["state"], f"""
block entry(state:u64)
{group_decode("g_","state")}
{constants("g_",{"one":1,"two":2,"sixteen":16,"sixtyfour":64})}
  g_rows_min:bool = compare.ge(g_rows,g_one)
  g_rows_max:bool = compare.le(g_rows,g_sixtyfour)
  g_rows_ok:bool = bool.and(g_rows_min,g_rows_max)
  g_n_min:bool = compare.ge(g_n,g_two)
  g_n_max:bool = compare.le(g_n,g_sixteen)
  g_n_ok:bool = bool.and(g_n_min,g_n_max)
  g_seen_ok:bool = compare.le(g_seen,g_rows)
  g_correct_ok:bool = compare.le(g_correct,g_seen)
  g_counts_ok:bool = bool.and(g_seen_ok,g_correct_ok)
  g_dimensions_ok:bool = bool.and(g_rows_ok,g_n_ok)
  g_payload_ok:bool = bool.and(g_counts_ok,g_dimensions_ok)
  g_valid:bool = bool.and(g_header_ok,g_payload_ok)
  ret(g_valid)
""", returns="bool")

def row_body(finish):
    params = ["state","p0","p1","p2","p3"] if finish else ["n","label","p0","p1","p2","p3"]
    typed = ",".join(f"{x}:u64" for x in params)
    if finish:
        entry = f"""block entry({typed})
{row_decode("e_","state")}
  e_valid:bool = call(state) {{"function":"price_row_valid"}}
  e_pending_true:bool = compare.eq(e_pending,e_one)
  e_ready:bool = bool.and(e_valid,e_pending_true)
  e_start:u64 = const() {{"value":8}}
  branch e_ready loop(e_n,e_label,p0,p1,p2,p3,e_start,e_bits,e_winner) invalid()"""
    else:
        entry = f"""block entry({typed})
{constants("e_",{"two":2,"sixteen":16,"zero":0,"m32":(1<<32)-1})}
  e_min:bool = compare.ge(n,e_two)
  e_max:bool = compare.le(n,e_sixteen)
  e_n_ok:bool = bool.and(e_min,e_max)
  e_label_ok:bool = compare.lt(label,n)
  e_valid:bool = bool.and(e_n_ok,e_label_ok)
  e_first:u64 = bit.and(p0,e_m32)
  branch e_valid loop(n,label,p0,p1,p2,p3,e_zero,e_first,e_zero) invalid()"""
    start = 8 if finish else 0
    end = 16 if finish else 8
    body = entry + f"""
block loop(ln:u64,ll:u64,l0:u64,l1:u64,l2:u64,l3:u64,li:u64,lb:u64,lw:u64)
{constants("l_",{"end":end})}
  l_more:bool = compare.lt(li,l_end)
  branch l_more lane(ln,ll,l0,l1,l2,l3,li,lb,lw) complete(ln,ll,lb,lw)
block lane(an:u64,al:u64,a0:u64,a1:u64,a2:u64,a3:u64,ai:u64,ab:u64,aw:u64)
{constants("a_",{"start":start,"zero":0,"one":1,"two":2,"s32":32,"m32":(1<<32)-1})}
  a_local:u64 = int.sub.checked(ai,a_start)
  a_pair_index:u64 = int.shr.checked(a_local,a_one)
  a_which_lane:u64 = bit.and(a_local,a_one)
  a_shift:u64 = int.mul.checked(a_which_lane,a_s32)
  a_pair_zero:bool = compare.eq(a_pair_index,a_zero)
  a_pair_two:bool = compare.eq(a_pair_index,a_two)
  a_pair_low:bool = compare.lt(a_pair_index,a_two)
  a_low:u64 = select(a_pair_zero,a0,a1)
  a_high:u64 = select(a_pair_two,a2,a3)
  a_pair:u64 = select(a_pair_low,a_low,a_high)
  a_shifted:u64 = int.shr.checked(a_pair,a_shift)
  a_bits:u64 = bit.and(a_shifted,a_m32)
  a_active:bool = compare.lt(ai,an)
  branch a_active active(an,al,a0,a1,a2,a3,ai,ab,aw,a_bits) padding(an,al,a0,a1,a2,a3,ai,ab,aw,a_bits)
block active(bn:u64,bl:u64,b0:u64,b1:u64,b2:u64,b3:u64,bi:u64,bb:u64,bw:u64,bits:u64)
  b_finite:bool = call(bits) {{"function":"price_fp32_finite"}}
  branch b_finite update(bn,bl,b0,b1,b2,b3,bi,bb,bw,bits) invalid()
block update(un:u64,ul:u64,u0:u64,u1:u64,u2:u64,u3:u64,ui:u64,ub:u64,uw:u64,ux:u64)
  u_better:bool = call(ux,ub) {{"function":"price_fp32_gt"}}
  u_bits:u64 = select(u_better,ux,ub)
  u_winner:u64 = select(u_better,ui,uw)
  u_one:u64 = const() {{"value":1}}
  u_next:u64 = int.add.checked(ui,u_one)
  jump loop(un,ul,u0,u1,u2,u3,u_next,u_bits,u_winner)
block padding(pn:u64,pl:u64,q0:u64,q1:u64,q2:u64,q3:u64,pi:u64,pb:u64,pw:u64,px:u64)
  p_zero:u64 = const() {{"value":0}}
  p_canonical:bool = compare.eq(px,p_zero)
  branch p_canonical advance(pn,pl,q0,q1,q2,q3,pi,pb,pw) invalid()
block advance(dn:u64,dl:u64,d0:u64,d1:u64,d2:u64,d3:u64,di:u64,db:u64,dw:u64)
  d_one:u64 = const() {{"value":1}}
  d_next:u64 = int.add.checked(di,d_one)
  jump loop(dn,dl,d0,d1,d2,d3,d_next,db,dw)
block complete(cn:u64,cl:u64,cb:u64,cw:u64)
{constants("c_",{"tag":ROW_TAG,"s32":32,"s36":36,"s40":40,"s45":45,"zero":0,"one":1,"eight":8})}
  c_winner:u64 = int.shl.checked(cw,c_s32)
  c_label:u64 = int.shl.checked(cl,c_s36)
  c_n:u64 = int.shl.checked(cn,c_s40)
"""
    if finish:
        body += "  c_pending:u64 = const() {\"value\":0}\n"
    else:
        body += """  c_more:bool = compare.gt(cn,c_eight)
  c_stage:u64 = select(c_more,c_one,c_zero)
  c_pending:u64 = int.shl.checked(c_stage,c_s45)
"""
    body += f"""  c_a:u64 = bit.or(c_tag,cb)
  c_b:u64 = bit.or(c_a,c_winner)
  c_c:u64 = bit.or(c_b,c_label)
  c_d:u64 = bit.or(c_c,c_n)
  c_result:u64 = bit.or(c_d,c_pending)
  ret(c_result)
block invalid()
  invalid_code:u64 = const() {{"value":{MAX64}}}
  ret(invalid_code)
"""
    return params, body

for is_finish in [False, True]:
    params, body = row_body(is_finish)
    function("price_row_finish" if is_finish else "price_row_first", params, body)

function("price_group_begin", ["rows","n"], f"""
block entry(rows:u64,n:u64)
{constants("b_",{"one":1,"two":2,"sixteen":16,"sixtyfour":64})}
  b_rows_min:bool = compare.ge(rows,b_one)
  b_rows_max:bool = compare.le(rows,b_sixtyfour)
  b_n_min:bool = compare.ge(n,b_two)
  b_n_max:bool = compare.le(n,b_sixteen)
  b_rows:bool = bool.and(b_rows_min,b_rows_max)
  b_n:bool = bool.and(b_n_min,b_n_max)
  b_valid:bool = bool.and(b_rows,b_n)
  branch b_valid pack(rows,n) invalid()
block pack(pr:u64,pn:u64)
{constants("bpack_",{"tag":GROUP_TAG,"s14":14,"s21":21})}
  bpack_rows:u64 = int.shl.checked(pr,bpack_s14)
  bpack_n:u64 = int.shl.checked(pn,bpack_s21)
  bpack_a:u64 = bit.or(bpack_tag,bpack_rows)
  bpack_result:u64 = bit.or(bpack_a,bpack_n)
  ret(bpack_result)
block invalid()
  invalid_code:u64 = const() {{"value":{MAX64}}}
  ret(invalid_code)
""")

function("price_group_add", ["group","row"], f"""
block entry(group:u64,row:u64)
  group_valid:bool = call(group) {{"function":"price_group_valid"}}
  row_valid:bool = call(row) {{"function":"price_row_valid"}}
  states_valid:bool = bool.and(group_valid,row_valid)
  branch states_valid inspect(group,row) invalid()
block inspect(igroup:u64,irow:u64)
{group_decode("i_g_","igroup")}
{row_decode("i_r_","irow")}
  i_complete:bool = compare.eq(i_r_pending,i_r_zero)
  i_room:bool = compare.lt(i_g_seen,i_g_rows)
  i_n_same:bool = compare.eq(i_r_n,i_g_n)
  i_a:bool = bool.and(i_complete,i_room)
  i_ok:bool = bool.and(i_a,i_n_same)
  branch i_ok add(igroup,i_r_winner,i_r_label) invalid()
block add(agroup:u64,awinner:u64,alabel:u64)
{constants("add_",{"zero":0,"one":1,"score_bit":128})}
  add_hit:bool = compare.eq(awinner,alabel)
  add_score:u64 = select(add_hit,add_score_bit,add_zero)
  add_seen:u64 = int.add.checked(agroup,add_one)
  add_result:u64 = int.add.checked(add_seen,add_score)
  ret(add_result)
block invalid()
  invalid_code:u64 = const() {{"value":{MAX64}}}
  ret(invalid_code)
""")

function("price_quality_decide", ["parent","candidate"], f"""
block entry(parent:u64,candidate:u64)
  parent_valid:bool = call(parent) {{"function":"price_group_valid"}}
  candidate_valid:bool = call(candidate) {{"function":"price_group_valid"}}
  states_valid:bool = bool.and(parent_valid,candidate_valid)
  branch states_valid inspect(parent,candidate) invalid()
block inspect(ip:u64,ic:u64)
{group_decode("q_p_","ip")}
{group_decode("q_c_","ic")}
  q_parent_complete:bool = compare.eq(q_p_seen,q_p_rows)
  q_candidate_complete:bool = compare.eq(q_c_seen,q_c_rows)
  q_rows_same:bool = compare.eq(q_p_rows,q_c_rows)
  q_n_same:bool = compare.eq(q_p_n,q_c_n)
  q_completed:bool = bool.and(q_parent_complete,q_candidate_complete)
  q_common:bool = bool.and(q_rows_same,q_n_same)
  q_valid:bool = bool.and(q_completed,q_common)
  branch q_valid decide(q_p_correct,q_c_correct,q_p_rows,q_p_n) invalid()
block decide(db:u64,da:u64,dr:u64,dn:u64)
{constants("dec_",{"zero":0,"one":1,"s8":8,"s16":16,"s24":24,"s32":32})}
  dec_improved:bool = compare.gt(da,db)
  dec_status:u64 = select(dec_improved,dec_one,dec_zero)
  dec_before:u64 = int.shl.checked(db,dec_s8)
  dec_after:u64 = int.shl.checked(da,dec_s16)
  dec_rows:u64 = int.shl.checked(dr,dec_s24)
  dec_n:u64 = int.shl.checked(dn,dec_s32)
  dec_a:u64 = bit.or(dec_status,dec_before)
  dec_b:u64 = bit.or(dec_a,dec_after)
  dec_c:u64 = bit.or(dec_b,dec_rows)
  dec_result:u64 = bit.or(dec_c,dec_n)
  ret(dec_result)
block invalid()
  invalid_code:u64 = const() {{"value":2}}
  ret(invalid_code)
""")

destination = ROOT / "price_group_quality.hepta"
with destination.open("x", encoding="utf-8") as stream:
    stream.write("\n".join(parts) + "\n")
print(destination)
