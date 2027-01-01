// Byte-only literal builder. No Core, VM, native, model or array inference.
function makeVariable24Fixtures() {
  const fill=(byte_length,fill_byte=0)=>({byte_length,fill_byte});
  const hex=bytes_hex=>({bytes_hex});
  function u32le(n) {
    if(!Number.isInteger(n)||n<0||n>0xffffffff)throw Error("U32_LITERAL");
    return [n&255,(n>>>8)&255,(n>>>16)&255,(n>>>24)&255].map(x=>x.toString(16).padStart(2,"0")).join("");
  }
  const header=(n,lo=0,hi=0)=>"5046544749563200"+u32le(2)+u32le(n)+u32le(lo)+u32le(hi)+u32le(128)+u32le(0);
  const rec=(center,radius="0000000000000000")=>u32le(center).repeat(128)+radius;
  const body=(records,lo=0,hi=0)=>header(records.length,lo,hi)+records.join("");
  const patch=(s,offset,replacement)=>s.slice(0,2*offset)+replacement+s.slice(2*offset+replacement.length);
  const b1=body([rec(0x01000000)]), b2=body([rec(0x01000000),rec(0x01000000)]);
  const q0=fill(512), qMinus128=hex("000000c3".repeat(128));
  const qLastNaN=hex("00000000".repeat(127)+"0000c07f");
  const b2BadCenter=patch(b2,32+520+127*4,u32le(0x02000001));
  const b2BadRadius=patch(b2,32+520+512,"0100000000008000");
  const cases=[
    ["n1_max_generation_hit",[q0,hex(body([rec(0x01000000)],0xffffffff,0xffffffff)),0xffffffff,0xffffffff],1],
    ["n2_high_generation_last_hit",[q0,hex(body([rec(0),rec(0x01000000)],1,0x80000001)),1,0x80000001],2],
    ["n12_last_hit",[q0,hex(body([...Array(11).fill(rec(0)),rec(0x01000000)],1,0x10000000)),1,0x10000000],12],
    ["n2_first_hit_order",[q0,hex(b2),0,0],1],
    ["n1_miss",[q0,hex(body([rec(0)])),0,0],0],
    ["n1_closed_radius_cap",[qMinus128,hex(body([rec(0x01800000,"0000000000008000")])),0,0],1],
    ["n1_radius_cap_minus_one",[qMinus128,hex(body([rec(0x01800000,"ffffffffffff7f00")])),0,0],0],
    ["generation_high_mismatch",[q0,hex(body([rec(0x01000000)],1,1)),1,2],0x80000003],
    ["generation_low_mismatch_at_max",[q0,hex(body([rec(0x01000000)],0xffffffff,0xffffffff)),0xfffffffe,0xffffffff],0x80000003],
    ["last_center_invalid_before_first_hit",[q0,hex(b2BadCenter),0,0],0x80000001],
    ["last_radius_invalid_before_first_hit",[q0,hex(b2BadRadius),0,0],0x80000001],
    ["last_query_nan_before_first_hit",[qLastNaN,hex(b1),0,0],0x80000000],
    ["finite_query_out_of_domain",[hex("010080c3"+"00000000".repeat(127)),hex(b1),0,0],0x80000000],
    ["query_length_precedes_empty_body",[fill(0),fill(0),0,0],0x80000000],
    ["body_short_header",[q0,fill(31),0,0],0x80000001],
    ["bad_magic",[q0,hex(patch(b1,0,"00")),0,0],0x80000001],
    ["bad_version",[q0,hex(patch(b1,8,u32le(1))),0,0],0x80000001],
    ["zero_count",[q0,hex(header(0)),0,0],0x80000001],
    ["count_65",[q0,hex(header(65)),0,0],0x80000001],
    ["bad_dimension",[q0,hex(patch(b1,24,u32le(127))),0,0],0x80000001],
    ["bad_reserved",[q0,hex(patch(b1,28,u32le(1))),0,0],0x80000001],
    ["wrong_extent",[q0,hex(b1+"00"),0,0],0x80000001],
    ["body_error_precedes_query_value_error",[qLastNaN,hex(b2BadRadius),0,0],0x80000001],
    ["generation_error_precedes_record_error",[q0,hex(b2BadCenter),0,1],0x80000003]
  ];
  const allocated=[1,1,1,1,1,1,1,0,0,0,0,1,1,0,0,0,0,0,0,0,0,0,0,0];
  const loans=[256,257,267,256,129,256,256,0,0,0,0,127,0,0,0,0,0,0,0,0,0,0,0,0];
  const quantizer=[128,128,128,128,128,128,128,0,0,0,0,128,1,0,0,0,0,0,0,0,0,0,0,0];
  const distance=[128,129,139,128,1,128,128,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0];
  return {cases,allocated,loans,quantizer,distance};
}
