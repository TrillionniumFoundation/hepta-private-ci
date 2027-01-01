// Exact rational inequalities for the stated positive two-parent filter theorem.
// BigInt only for rational arithmetic; no candidate model is run.
function req(ok,why){if(!ok)throw Error(why);}
function maxFrac(a,b){return a.n*b.d>=b.n*a.d?a:b;}
function upperLess(a,n,d){return a.n*d<n*a.d;}
function errorOfBounds(un,ud,ln,ld){
 req(un>=ud&&ln<=ld&&ln>0n,"valid enclosing ratios");
 return maxFrac({n:un-ud,d:ud},{n:ld-ln,d:ld});
}
function ceiling18(a){return String((a.n*10n**18n+a.d-1n)/a.d)+"e-18";}
export function verifyConditionalBounds(){
 const D=1n<<53n, T=64n, K=6n*T, rows=[];
 req((1n<<72n)>73n,"truncated Beta lower mean");
 req(146n**4n===454371856n&&146n**4n<(1n<<29n),"strengthened path bound");
 req(256n*(D-146n)>146n*D,"rounded positive coefficients exceed 2^-8");
 req(942<1022,"updates, summaries and normalized divisions remain normal");
 for(const [label,k]of [["direct_complement",1n],["baseline_subtraction",146n]]){
  const up=(D+k)**K*(D+1n), ud=(D-k)**K*(D-2n);
  const low=(D-k)**K*(D-1n), ld=(D+k)**K*(D+2n);
  const joint=errorOfBounds(up,ud,low,ld);
  const one=errorOfBounds(up*(D+k)**4n*(D+2n),ud*D**5n,
                         low*(D-k)**4n*(D-2n),ld*D**5n);
  const evidence=errorOfBounds((D+k)**K*(D+1n)**T*(D+2n),D**(K+T)*(D-1n),
                              (D-k)**K*(D-1n)**T*(D-2n),D**(K+T)*(D+1n));
  const covariance={n:5n*one.n*D+20n*one.d,d:one.d*D};
  req(upperLess(joint,13n,10n**12n),"joint bound below 1.3e-11");
  req(upperLess(one,13n,10n**12n),"positive forecast/evidence bound below 1.3e-11");
  req(upperLess(evidence,63n,10n**13n),"flow evidence bound below 6.3e-12");
  if(k===1n){
   req(upperLess(joint,9n,10n**14n),"direct joint bound below 9e-14");
   req(upperLess(one,9n,10n**14n),"direct positive functional below 9e-14");
   req(upperLess(covariance,46n,10n**14n),"direct covariance envelope below 4.6e-13");
  }
  rows.push({label,per_factor_relative_error:String(k)+"/2^53",
    posterior_relative_error_upper:ceiling18(joint),
    positive_one_step_relative_error_upper:ceiling18(one),
    accumulated_evidence_relative_error_upper:ceiling18(evidence),
    covariance_absolute_error_envelope:ceiling18(covariance)});
 }
 return {schema:"hepta.pred-continuous.conditional-roundoff-inequalities.v2",result:"pass",
         horizon:64,exact_path_lower_exponent:-922,computed_state_lower_exponent:-923,
         additional_two_coefficient_product_lower_exponent:-940,conservative_division_lower_exponent:-942,factors_per_path_step:6,unit_roundoff:"1/2^53",rows,
         execution_scope:"exact rational inequality checks only",
         assumes_binary64_round_to_nearest:true,
         assumes_positive_fsum_relative_error_at_most:"2/2^53",
         assumes_signed_fsum_absolute_error_at_most:"2/2^53 times sum of absolute inputs",
         validates_runtime_fsum_implementation:false,model_calls:0,hia_calls:0,native_calls:0};
}
