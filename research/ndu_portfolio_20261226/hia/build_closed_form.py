"""Emit the exact closed-form integer solution of the same frozen grid problem."""

from build_inputs import NAME, ROOT, oracle
import json


SOURCE = f"""hia-asm.v1 hepta.hia.program.v8 {NAME}_closed
exports({NAME})
fn {NAME}(m0:i16,m1:i16,v0:u16,covariance:i16,v1:u16,gamma:u16) -> (u8) effects(trap) entry(entry)
block entry(m0:i16,m1:i16,v0:u16,covariance:i16,v1:u16,gamma:u16)
  mw0:i64 = int.cast(m0) {{"mode":"checked"}}
  mw1:i64 = int.cast(m1) {{"mode":"checked"}}
  vw0:i64 = int.cast(v0) {{"mode":"checked"}}
  cw:i64 = int.cast(covariance) {{"mode":"checked"}}
  vw1:i64 = int.cast(v1) {{"mode":"checked"}}
  gw:i64 = int.cast(gamma) {{"mode":"checked"}}
  cov_square:i64 = int.mul.checked(cw,cw)
  diag_product:i64 = int.mul.checked(vw0,vw1)
  psd:bool = compare.le(cov_square,diag_product)
  branch psd valid(mw0,mw1,vw0,cw,vw1,gw) invalid()
block invalid()
  invalid_code:u8 = const() {{"value":255}}
  ret(invalid_code)
block valid(a:i64,b:i64,va:i64,cab:i64,vb:i64,g:i64)
  z:i64 = const() {{"value":0}}
  two:i64 = const() {{"value":2}}
  delta:i64 = int.sub.checked(a,b)
  diag_sum:i64 = int.add.checked(va,vb)
  double_cov:i64 = int.mul.checked(two,cab)
  curvature:i64 = int.sub.checked(diag_sum,double_cov)
  d:i64 = int.mul.checked(g,curvature)
  hedge:i64 = int.sub.checked(vb,cab)
  risk_hedge:i64 = int.mul.checked(g,hedge)
  m:i64 = int.add.checked(delta,risk_hedge)
  curved:bool = compare.gt(d,z)
  branch curved quadratic(d,m) linear(delta)
block linear(linear_delta:i64)
  linear_zero:i64 = const() {{"value":0}}
  linear_positive:bool = compare.gt(linear_delta,linear_zero)
  branch linear_positive high() low()
block quadratic(qd:i64,qm:i64)
  quadratic_zero:i64 = const() {{"value":0}}
  at_low:bool = compare.le(qm,quadratic_zero)
  branch at_low low() upper(qd,qm)
block upper(ud:i64,um:i64)
  at_high:bool = compare.ge(um,ud)
  branch at_high high() rounded(ud,um)
block low()
  low_result:u8 = const() {{"value":0}}
  ret(low_result)
block high()
  high_result:u8 = const() {{"value":16}}
  ret(high_result)
block rounded(rd:i64,rm:i64)
  grid_scale:i64 = const() {{"value":16}}
  rtwo:i64 = const() {{"value":2}}
  one:i64 = const() {{"value":1}}
  numerator:i64 = int.mul.checked(grid_scale,rm)
  quotient:i64 = int.div.checked(numerator,rd)
  remainder:i64 = int.rem.checked(numerator,rd)
  twice_remainder:i64 = int.mul.checked(rtwo,remainder)
  round_up:bool = compare.gt(twice_remainder,rd)
  successor:i64 = int.add.checked(quotient,one)
  chosen:i64 = select(round_up,successor,quotient)
  result:u8 = int.cast(chosen) {{"mode":"checked"}}
  ret(result)
end
"""


def closed_form(args):
    m0, m1, v0, c, v1, gamma = args
    if c * c > v0 * v1:
        return 255
    delta = m0 - m1
    d = gamma * (v0 - 2 * c + v1)
    m = delta + gamma * (v1 - c)
    if d == 0:
        return 16 if delta > 0 else 0
    if m <= 0:
        return 0
    if m >= d:
        return 16
    quotient, remainder = divmod(16 * m, d)
    return quotient + (2 * remainder > d)


def main():
    workload = json.loads((ROOT / "workload.json").read_text())
    for case in workload["cases"]:
        assert closed_form(case["arguments"]) == oracle(case["arguments"])
    # Exact half-grid maxima distinguish tie-to-smaller from ordinary round().
    ties = [(0, 1, 4, 0, 4, 4), (1, 0, 4, 0, 4, 4),
            (3, 0, 4, 0, 4, 4), (0, 3, 4, 0, 4, 4)]
    for args in ties:
        assert closed_form(args) == oracle(args)
    (ROOT / "selector_closed.hia").write_text(SOURCE)
    print(json.dumps({"frozen_cases_checked_in_python": len(workload["cases"]),
                      "additional_exact_ties_checked_in_python": len(ties),
                      "native_execution_claimed": False}))


if __name__ == "__main__":
    main()
