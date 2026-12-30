"""Build a closed HIA binary64 descent bound plus the explicit scalar SSE2 reference."""
from pathlib import Path
import argparse
import hashlib
import json
import sys

EXTRA = r'''
fn mul_up_nonnegative(a:u64,b:u64) -> (u64) effects(read,write,trap) entry(entry)
block entry(a:u64,b:u64)
  zero:u64 = const() {"value":0}
  azero:bool = compare.eq(a,zero)
  bzero:bool = compare.eq(b,zero)
  exact_zero:bool = bool.or(azero,bzero)
  branch exact_zero zero_value() multiply(a,b)
block zero_value()
  z:u64 = const() {"value":0}
  ret(z)
block multiply(x:u64,y:u64)
  rn:u64 = call(x,y) {"function":"mul64"}
  upper:u64 = call(rn) {"function":"up_nonnegative"}
  ret(upper)
end
fn up_nonnegative(x:u64) -> (u64) effects(trap) entry(entry)
block entry(x:u64)
  infinity:u64 = const() {"value":9218868437227405312}
  finite:bool = compare.lt(x,infinity)
  branch finite bump(x) special(x)
block bump(v:u64)
  one:u64 = const() {"value":1}
  answer:u64 = int.add.wrap(v,one)
  ret(answer)
block special(s:u64)
  ret(s)
end
fn down_signed(x:u64) -> (u64) effects(trap) entry(entry)
block entry(x:u64)
  mask:u64 = const() {"value":9223372036854775807}
  mag:u64 = bit.and(x,mask)
  infinity:u64 = const() {"value":9218868437227405312}
  finite:bool = compare.lt(mag,infinity)
  branch finite finite_value(x,mag) special(x)
block special(s:u64)
  ret(s)
block finite_value(v:u64,m:u64)
  zero:u64 = const() {"value":0}
  iszero:bool = compare.eq(m,zero)
  branch iszero zero_value() nonzero(v)
block zero_value()
  minneg:u64 = const() {"value":9223372036854775809}
  ret(minneg)
block nonzero(vn:u64)
  sign:u64 = const() {"value":9223372036854775808}
  signbit:u64 = bit.and(vn,sign)
  z:u64 = const() {"value":0}
  negative:bool = compare.ne(signbit,z)
  branch negative decrement_value(vn) decrement_bits(vn)
block decrement_value(vneg:u64)
  onen:u64 = const() {"value":1}
  lowern:u64 = int.add.wrap(vneg,onen)
  ret(lowern)
block decrement_bits(vpos:u64)
  onep:u64 = const() {"value":1}
  lowerp:u64 = int.sub.wrap(vpos,onep)
  ret(lowerp)
end
fn decline_bound(pred:u64,eps_rhs:u64,eps_h:u64,norm:u64,nonlinear:u64) -> (u64) effects(read,write,trap) entry(entry)
block entry(pred:u64,eps_rhs:u64,eps_h:u64,norm:u64,nonlinear:u64)
  infinity:u64 = const() {"value":9218868437227405312}
  vpred:bool = compare.lt(pred,infinity)
  vrhs:bool = compare.lt(eps_rhs,infinity)
  vh:bool = compare.lt(eps_h,infinity)
  vnorm:bool = compare.lt(norm,infinity)
  vnonlin:bool = compare.lt(nonlinear,infinity)
  valid0:bool = bool.and(vpred,vrhs)
  valid1:bool = bool.and(vh,vnorm)
  valid2:bool = bool.and(valid0,valid1)
  valid:bool = bool.and(valid2,vnonlin)
  branch valid calculate(pred,eps_rhs,eps_h,norm,nonlinear) invalid()
block invalid()
  nan:u64 = const() {"value":9221120237041090560}
  ret(nan)
block calculate(p:u64,e:u64,h:u64,r:u64,n:u64)
  half:u64 = const() {"value":4602678819172646912}
  sign:u64 = const() {"value":9223372036854775808}
  rhs_hi:u64 = call(e,r) {"function":"mul_up_nonnegative"}
  half_h_hi:u64 = call(half,h) {"function":"mul_up_nonnegative"}
  h_r_hi:u64 = call(half_h_hi,r) {"function":"mul_up_nonnegative"}
  h_rr_hi:u64 = call(h_r_hi,r) {"function":"mul_up_nonnegative"}
  rhs_negative:u64 = bit.xor(rhs_hi,sign)
  l1_rn:u64 = call(p,rhs_negative) {"function":"add64"}
  l1:u64 = call(l1_rn) {"function":"down_signed"}
  h_negative:u64 = bit.xor(h_rr_hi,sign)
  l2_rn:u64 = call(l1,h_negative) {"function":"add64"}
  l2:u64 = call(l2_rn) {"function":"down_signed"}
  n_negative:u64 = bit.xor(n,sign)
  l3_rn:u64 = call(l2,n_negative) {"function":"add64"}
  lower:u64 = call(l3_rn) {"function":"down_signed"}
  ret(lower)
end
fn decline_gate(pred:u64,eps_rhs:u64,eps_h:u64,norm:u64,nonlinear:u64) -> (u32) effects(read,write,trap) entry(entry)
block entry(pred:u64,eps_rhs:u64,eps_h:u64,norm:u64,nonlinear:u64)
  lower:u64 = call(pred,eps_rhs,eps_h,norm,nonlinear) {"function":"decline_bound"}
  zero:u64 = const() {"value":0}
  infinity:u64 = const() {"value":9218868437227405312}
  positive:bool = compare.gt(lower,zero)
  below_inf:bool = compare.lt(lower,infinity)
  accepted:bool = bool.and(positive,below_inf)
  yes:u32 = const() {"value":1}
  no:u32 = const() {"value":0}
  answer:u32 = select(accepted,yes,no)
  ret(answer)
end
'''

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--hepta-root', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    sys.path.insert(0, args.hepta_root)
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_core_api import build_core
    from hepta.hia_binary64_sse2 import reference_program, verify_binary64_library, SELECTION, REFERENCE_SHA256
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    reference = Path(args.hepta_root, 'hepta', 'hia_binary64_r50_reference.hepta').read_bytes()
    assert hashlib.sha256(reference).hexdigest() == REFERENCE_SHA256
    source = reference.decode('ascii').replace('exports(add64,mul64)', 'exports(decline_bound,decline_gate)') + EXTRA
    assembly = out / 'decline_bound.hepta'
    assembly.write_text(source)
    checked = assemble_program(source, source_name=assembly.name)
    result = build_core(checked, out / 'decline_bound.so', kind='shared', linker='ld')
    result['source_sha256'] = hashlib.sha256(source.encode()).hexdigest()
    result['reference_sha256'] = REFERENCE_SHA256
    (out / 'decline_build.json').write_text(json.dumps(result, indent=2, sort_keys=True))
    scalar = reference_program()
    scalar_result = build_core(scalar, out / 'binary64_scalar.so', kind='shared', linker='ld', binary64_sse2=SELECTION)
    verify_binary64_library(scalar, library=out / 'binary64_scalar.so', receipt=scalar_result, binary64_sse2=SELECTION)
    (out / 'scalar_build.json').write_text(json.dumps(scalar_result, indent=2, sort_keys=True))
    print(json.dumps({'source_sha256':result['source_sha256'], 'core_sha256':checked.sha256,
                      'generic_library_bytes':(out/'decline_bound.so').stat().st_size,
                      'scalar_library_bytes':(out/'binary64_scalar.so').stat().st_size,
                      'scalar_profile':scalar_result.get('profile')}, sort_keys=True))

if __name__ == '__main__':
    main()
