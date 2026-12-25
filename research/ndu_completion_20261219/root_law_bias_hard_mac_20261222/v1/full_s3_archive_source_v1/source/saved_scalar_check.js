function savedCheck(input) {
function I(s){return s.startsWith("-")?-BigInt(s.slice(1)):BigInt(s);}
function gcd(a,b){a=a<0n?-a:a;while(b){let t=a%b;a=b;b=t;}return a;}
function F(n,d=1n){if(d<=0n)throw Error("denominator");let z=gcd(n,d);return [n/z,d/z];}
function R(x){return F(I(x.numerator_hex),I(x.denominator_hex));}
function A(a,b){return F(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);}
function N(a){return [-a[0],a[1]];}
function M(a,b){return F(a[0]*b[0],a[1]*b[1]);}
function E(a,b){return a[0]===b[0]&&a[1]===b[1];}
function W(a){let h=n=>(n<0n?"-0x"+(-n).toString(16):"0x"+n.toString(16));return {numerator_hex:h(a[0]),denominator_hex:h(a[1])};}
function dot(a,b){if(a.length!==64||b.length!==64)throw Error("dimension");return a.reduce((v,x,j)=>A(v,M(x,b[j])),F(0n));}
function D(a){if(!a[0])return 0;let n=a[0]<0n?-a[0]:a[0],d=a[1],sn=Math.max(0,n.toString(2).length-52),sd=Math.max(0,d.toString(2).length-52);return (a[0]<0n?-1:1)*Number(n>>BigInt(sn))/Number(d>>BigInt(sd))*2**(sn-sd);}
function H(x){let m=/^(-?)0x([0-9a-f]+)\.([0-9a-f]+)p([+-]?[0-9]+)$/.exec(x);if(!m)throw Error("float hex");let n=BigInt("0x"+m[2]+m[3])*(m[1]?-1n:1n),e=Number(m[4])-4*m[3].length;return e>=0?F(n<<BigInt(e)):F(n,1n<<BigInt(-e));}
let out={schema:"hepta.hard-mac.S3.saved-scalar-check.v1",new_model_calls:0,new_gradient_calls:0,new_LP_solves:0,seeds:[],trials:[]};
for(let c of input.certificates){
 let g=c.gradients.concat([c.cost_gradient]).map(row=>row.map(R)),d=c.LP.primal.map(R),p=g.map(row=>dot(row,d)),want=[p[1],p[2],N(p[3])];
 if(!want.every((v,j)=>E(v,R(c.LP.certificate.primal_products[j])))||!E(p[0],R(c.LP.certificate.optimal_value)))throw Error("saved primal mismatch");
 out.seeds.push({seed:c.seed,products_exact:p.map(W),products_display:p.map(D),pixel_zero:p[2][0]===0n,cost_zero:p[3][0]===0n,dual:c.LP.dual});
 for(let item of input.trials.filter(x=>x.proposal.seed===c.seed)){
  let v=item.proposal,s=item.summary,steps=v.proposed_bias_hex.map((x,j)=>A(H(x),N(H(v.original_bias_hex[j]))));
  if(!steps.every((x,j)=>E(x,R(v.actual_steps[j]))))throw Error("actual words differ");
  let prod=g.map(row=>dot(row,steps));
  if(!prod.every((x,j)=>E(x,R(v.actual_products[j]))&&E(x,R(v.actual_directional_products[j]))))throw Error("actual products differ");
  let mean=Object.fromEntries(Object.entries(s.mean_delta).map(([k,x])=>[k,R(x)]));
  if(!E(mean.macs,R(s.mean_integer_MAC_delta)))throw Error("integer mean");
  let lo=F(BigInt(s.root_net_CE_gain.lo),1n<<160n),hi=F(BigInt(s.root_net_CE_gain.hi),1n<<160n);
  let checks={root_net_CE_strict_increase:lo[0]>0n,mean_quality_nondecrease:mean.quality[0]>=0n,mean_pixel_error_nonincrease:mean.pixel_error[0]<=0n,actual_reference_Armijo_quarter:A(M(lo,F(4n)),N(prod[0]))[0]>=0n,mean_path_MAC_nonincrease:mean.macs[0]<=0n};
  if(JSON.stringify(Object.keys(checks).sort())!==JSON.stringify(Object.keys(item.decision.checks).sort())||Object.keys(checks).some(k=>checks[k]!==item.decision.checks[k]))throw Error("gate mismatch");
  out.trials.push({seed:c.seed,k:v.k,products_exact:prod.map(W),products_display:prod.map(D),mean_delta_exact:s.mean_delta,mean_delta_display:Object.fromEntries(Object.entries(mean).map(([k,x])=>[k,D(x)])),gain_exact:s.root_net_CE_gain,gain_display:[D(lo),D(hi)],gain_prediction_ratio:D(M(lo,F(prod[0][1],prod[0][0]))),pixel_over_t2:D(M(mean.pixel_error,F(1n<<BigInt(2*v.k)))),MAC_over_t2:D(M(mean.macs,F(1n<<BigInt(2*v.k)))),checks,negative_counts:s.negative_counts});
 }
}
return out;
}

function checkQuantizationBound(rows) {
 const Q = 1n << 52n;
 const hex = s => s.startsWith("-") ? -BigInt(s.slice(1)) : BigInt(s);
 return rows.map(v => ({seed:v.seed, k:v.k,
  MAC_delta_exceeds_uniform_two_endpoint_qplus_bound:
   hex(v.mean_delta_exact.macs.numerator_hex)*Q >
   9600n*hex(v.mean_delta_exact.macs.denominator_hex)}));
}

