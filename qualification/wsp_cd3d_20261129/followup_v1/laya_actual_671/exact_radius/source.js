function exactLayaEffectiveRadius(manifest, scalarAudit) {
  "use strict";
  const parentSha = "52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73";
  const childSha = "ddc4dbbb17d14a33b468bb1282281455941f944d84b868a8bb49f22432e2246f";
  const p = manifest.patch;
  if (manifest.source_sha256 !== parentSha || manifest.target_sha256 !== childSha ||
      p.tensor_name !== "model.scorer.3.A" || p.dtype !== "F32" ||
      p.tensor_file_offset !== 6496 || p.tensor_byte_length !== 3072 ||
      p.source_size_bytes !== 9572 || p.changes.length !== 671 ||
      scalarAudit.parent.sha256 !== parentSha || scalarAudit.direct_child.sha256 !== childSha ||
      scalarAudit.outside_target_byte_differences !== 0 ||
      scalarAudit.final_scorer_B.parent_bits_hex !== "3a815df7" ||
      scalarAudit.final_scorer_B.candidate_bits_hex !== "3a815df7") {
    throw Error("input identity or scope mismatch");
  }
  // Every finite IEEE-754 binary32 is exactly an integer times 2^-149.
  function scaled149(hex, littleEndian) {
    if (!/^[0-9a-f]{8}$/.test(hex)) throw Error("invalid F32 hex");
    const digits = littleEndian ? hex.match(/../g).reverse().join("") : hex;
    const u = BigInt("0x" + digits);
    const e = Number((u >> 23n) & 255n);
    if (e === 255) throw Error("non-finite F32");
    const m = u & 8388607n;
    const n = e === 0 ? m : (8388608n + m) << BigInt(e - 1);
    return (u >> 31n) === 0n ? n : -n;
  }
  function gcd(a,b) { while (b !== 0n) { const t=a%b; a=b; b=t; } return a; }
  function rational(n,d) {
    const g=gcd(n,d);
    return {numerator:(n/g).toString(),denominator:(d/g).toString()};
  }
  function isqrt(n) {
    if (n < 0n) throw Error("negative sqrt");
    if (n < 2n) return n;
    let x = 1n << BigInt(Math.ceil(n.toString(2).length / 2));
    for (;;) { const y=(x+n/x)>>1n; if (y>=x) return x; x=y; }
  }
  let sumDeltaSquared = 0n, previous = -1, changedBytes = 0;
  for (const c of p.changes) {
    if (!Number.isInteger(c.index) || c.index <= previous || c.index >= 768 ||
        c.index < 0 || c.file_offset !== 6496+4*c.index ||
        c.expected_hex === c.replacement_hex) throw Error("bad change binding");
    const a=scaled149(c.expected_hex,true), b=scaled149(c.replacement_hex,true);
    const d=b-a;
    if (d===0n) throw Error("bit change without numeric change");
    sumDeltaSquared += d*d;
    for (let j=0;j<8;j+=2) changedBytes += +(c.expected_hex.slice(j,j+2)!==c.replacement_hex.slice(j,j+2));
    previous=c.index;
  }
  if (changedBytes!==1843 || manifest.changed_bytes!==1843) throw Error("byte count mismatch");
  const fixedB=scaled149(scalarAudit.final_scorer_B.parent_bits_hex,false);
  const numerator=fixedB*fixedB*sumDeltaSquared, denominator=1n<<596n;
  const radiusNumerator=2083n, radiusDenominator=1000000n;
  const lhs=numerator*radiusDenominator*radiusDenominator;
  const rhs=radiusNumerator*radiusNumerator*denominator;
  const scale=1000000000000000000n;
  const lo=isqrt((numerator*scale*scale)/denominator), hi=lo+1n;
  if (!(lo*lo*denominator<=numerator*scale*scale &&
        hi*hi*denominator>numerator*scale*scale)) throw Error("invalid outward sqrt bracket");
  return {
    schema:"hepta.laya.actual-stored-a-exact-effective-radius.v1",
    status:lhs<rhs?"PASS_STRICTLY_INSIDE_FIXED_IDEAL_RADIUS":"OUTSIDE_OR_EQUAL",
    parent_sha256:parentSha,candidate_sha256:childSha,
    exact_scalar_B:rational(fixedB,1n<<149n),
    exact_delta_A_squared_l2:rational(sumDeltaSquared,1n<<298n),
    exact_B_delta_A_squared_l2:rational(numerator,denominator),
    radius:rational(radiusNumerator,radiusDenominator),
    positive_cross_product_gap:(rhs-lhs).toString(),
    norm_enclosure:{lower_numerator:lo.toString(),upper_numerator:hi.toString(),denominator:scale.toString(),lower_inclusive:true,upper_strict:true},
    accounting:{patch_words:671,finite_F32_words_decoded_as_exact_dyadics:1343,model_forwards:0,matrix_products:0,labels_decoded:0,training_steps:0,weight_writes:0},
    scope:"Exact real-arithmetic norm of B_fixed*(A_candidate-A_parent), bound to original patch manifest and scalar audit. No merged-weight F32 identity, split-forward rounding bound, quality-row cache identity, accuracy, payoff, or NDU certificate is inferred."
  };
}
