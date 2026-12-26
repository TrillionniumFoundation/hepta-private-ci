"use strict";
// Affine two-diffusion-atom / one-reset reference for equations (13)-(16).
// Caller supplies the unchanged bounded makeNduRationalV1 instance.
// No model, IO, time, RNG, imports, or floating-point utility arithmetic.
function makeJointQviAffineReferenceV1(R) {
  const book = {calls: 0, complete: 0, rejected: 0};
  const names = ["h", "r", "lambda", "c", "ay", "az", "au", "j0", "j1", "ym", "yp", "w"];
  const cap = 8;
  function call(raw) {
    if (book.calls === cap) return {status: "rejected", code: "call_cap", book: {...book}, work: {...R.work}};
    book.calls += 1;
    try {
      R.exactObject(raw, names);
      const q = Object.fromEntries(names.map(k => [k, R.read(raw[k])]));
      if (R.cmp(q.h, R.zero) <= 0 || R.cmp(q.r, R.zero) <= 0) R.fail("positive_step_and_noise");
      if (R.cmp(q.lambda, R.zero) <= 0 || R.cmp(q.j1, R.zero) < 0) R.fail("jump_and_reset_domain");
      const cjump = R.add(q.lambda, q.au);
      if (R.cmp(cjump, R.zero) < 0) R.fail("jump_comparison");
      const two = R.read("2"), half = R.read("1/2");
      const lyminus = R.cmp(q.ay, R.zero) < 0 ? R.neg(q.ay) : R.zero;
      const cfl = R.mul(q.h, R.sum([lyminus, R.div(R.abs(q.az), q.r), cjump]));
      if (R.cmp(cfl, R.one) > 0) R.fail("cfl");
      // p=(1/2,1/2), m=(-r,+r), E[m]=0, C=r^2.
      const ybar = R.mul(half, R.add(q.ym, q.yp));
      const z = R.div(R.sub(q.yp, q.ym), R.mul(two, q.r));
      const u = R.sub(R.add(q.j0, R.mul(q.j1, q.w)), ybar);
      const fbar = R.sum([q.c, R.mul(q.ay, ybar), R.mul(q.az, z), R.mul(q.au, u)]);
      const value = R.sum([ybar, R.mul(q.h, fbar), R.mul(R.mul(q.h, q.lambda), u)]);
      const common = R.sub(R.add(R.one, R.mul(q.h, q.ay)), R.mul(q.h, cjump));
      const tilt = R.div(R.mul(q.h, q.az), q.r);
      const partials = [
        R.mul(half, R.sub(common, tilt)),
        R.mul(half, R.add(common, tilt)),
        R.mul(R.mul(q.h, cjump), q.j1)
      ];
      if (partials.some(x => R.cmp(x, R.zero) < 0)) R.fail("internal_nonnegative_partials");
      const row = R.sum(partials);
      const lyplus = R.cmp(q.ay, R.zero) > 0 ? q.ay : R.zero;
      const excessJ = R.cmp(q.j1, R.one) > 0 ? R.sub(q.j1, R.one) : R.zero;
      const stable = R.add(R.one, R.mul(q.h, R.add(lyplus, R.mul(cjump, excessJ))));
      if (R.cmp(row, stable) > 0) R.fail("internal_row_bound");
      const constant = R.mul(q.h, R.add(q.c, R.mul(cjump, q.j0)));
      const independent = R.sum([constant, R.mul(partials[0], q.ym),
        R.mul(partials[1], q.yp), R.mul(partials[2], q.w)]);
      if (R.cmp(value, independent) !== 0) R.fail("internal_affine_identity");
      book.complete += 1;
      return {
        status: "complete", value: R.text(value), ybar: R.text(ybar), z: R.text(z), u: R.text(u),
        partials: partials.map(R.text), cfl: R.text(cfl), row_sum: R.text(row),
        stability_factor: R.text(stable), constant: R.text(constant),
        book: {...book}, work: {...R.work}
      };
    } catch (e) {
      book.rejected += 1;
      return {status: "rejected", code: typeof e.code === "string" ? e.code : String(e.message),
        book: {...book}, work: {...R.work}};
    }
  }
  return {call, book, cap};
}
