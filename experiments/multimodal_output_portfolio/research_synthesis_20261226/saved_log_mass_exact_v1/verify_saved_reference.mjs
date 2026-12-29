#!/usr/bin/env node
// Reproduce the root's exact arithmetic check of an already retained result.
// No model, native numeric worker, exp/log, network, or target is executed.
import fs from "node:fs";
import crypto from "node:crypto";
function verifySavedReference(result, sha256) {
  const assert=(x,m)=>{if(!x)throw new Error(m);};
  const abs=x=>x<0n?-x:x, gcd=(a,b)=>{a=abs(a);b=abs(b);while(b){const c=a%b;a=b;b=c;}return a;};
  const F=(n,d=1n)=>{n=BigInt(n);d=BigInt(d);assert(d!==0n,"zero denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return[n/g,d/g];};
  const add=(a,b)=>F(a[0]*b[1]+b[0]*a[1],a[1]*b[1]), neg=a=>[-a[0],a[1]], sub=(a,b)=>add(a,neg(b)), mul=(a,b)=>F(a[0]*b[0],a[1]*b[1]), div=(a,b)=>F(a[0]*b[1],a[1]*b[0]), cmp=(a,b)=>{const v=a[0]*b[1]-b[0]*a[1];return v<0n?-1:v>0n?1:0;}, eq=(a,b)=>cmp(a,b)===0;
  const out=a=>({numerator:a[0].toString(),denominator:a[1].toString()}), inp=a=>F(a.numerator,a.denominator);
  const bytes=hex=>{assert(typeof hex==="string"&&/^(?:[0-9a-f]{2})*$/.test(hex),"invalid hex");return Uint8Array.from(hex.match(/../g)||[],x=>parseInt(x,16));};
  function fromWord(hex, allowNegativeInfinity=false){assert(hex.length===16,"word length");const b=bytes(hex);let u=0n;for(let k=0;k<8;k++)u|=BigInt(b[k])<<BigInt(8*k);const sign=u>>63n,e=(u>>52n)&2047n,f=u&((1n<<52n)-1n);if(e===2047n){assert(allowNegativeInfinity&&sign===1n&&f===0n,"nonfinite word");return null;}let n=e===0n?f:(1n<<52n)+f;let power=e===0n?-1074:Number(e)-1075;if(sign)n=-n;return power>=0?F(n<<BigInt(power)):F(n,1n<<BigInt(-power));}
  function fromNumber(x){assert(typeof x==="number"&&Number.isFinite(x),"nonfinite scalar");const b=new ArrayBuffer(8),v=new DataView(b);v.setFloat64(0,x,true);return fromWord(Array.from(new Uint8Array(b),x=>x.toString(16).padStart(2,"0")).join(""));}
  function validateArray(x,shape){assert(x.dtype==="<f8"&&JSON.stringify(x.shape)===JSON.stringify(shape),"array schema");const b=bytes(x.c_order_hex);assert(b.length===shape.reduce((a,v)=>a*v,1)*8,"array length");assert(sha256(b)===x.sha256,"array hash");return x.c_order_hex.match(/.{16}/g);}
  const one=F(1),zero=F(0),R=F(27,20),amp=F(1,4),denom=1n<<40n,cache=new Map(),masses=[],guards=[];let strictRows=0,forcedRows=0,minusInfinityWords=0,finiteNonzeroWords=0,zeroWords=0,profilesChecked=0,grossWordsChecked=0,feeWordsChecked=0;
  function expBounds(hex){if(cache.has(hex))return cache.get(hex);const ell=fromWord(hex,true);let ans;
    if(ell===null)ans={word_le_hex:hex,kind:"negative_infinity_exact_zero",lower_units:"0",upper_units:"0"};
    else {const t=neg(ell);assert(cmp(t,zero)>=0&&cmp(t,F(3))<=0,"finite log outside [-3,0]");if(eq(t,zero))ans={word_le_hex:hex,kind:"zero_exact_one",lower_units:denom.toString(),upper_units:denom.toString()};
      else {let S=one,T=one;for(let k=1;k<=20;k++){T=div(mul(T,t),F(k));S=add(S,T);}const T21=div(mul(T,t),F(21)),tail=div(T21,sub(one,div(t,F(22)))),upperExp=add(S,tail),L=div(one,upperExp),U=div(one,S);const lo=L[0]*denom/L[1],hi=(U[0]*denom+U[1]-1n)/U[1];assert(lo>=0n&&lo<=hi&&hi<=denom,"exp interval");assert(cmp(F(lo,denom),L)<=0&&cmp(F(hi,denom),U)>=0,"outward rounding");ans={word_le_hex:hex,kind:"finite_Taylor20_geometric_tail21",t:out(t),lower_units:lo.toString(),upper_units:hi.toString()};}}
    cache.set(hex,ans);return ans;
  }
  assert(result.passed===true&&result.paired_results.length===4,"source result scope");
  for(let i=0;i<result.paired_results.length;i++){const pair=result.paired_results[i];assert(pair.node_rows.length===21,"node count");
    for(const node of pair.node_rows){const gross=validateArray(node.gross_words,[2]);for(const word of gross){const value=fromWord(word);assert(cmp(value,zero)>=0&&cmp(value,one)<=0,"gross outside [0,1]");grossWordsChecked++;}const words=validateArray(node.log_policy_words,[2,3]);
      for(let row=0;row<2;row++){const bs=words.slice(row*3,row*3+3).map(expBounds);let lower=0n,upper=0n;for(const b of bs){lower+=BigInt(b.lower_units);upper+=BigInt(b.upper_units);if(b.kind==="negative_infinity_exact_zero")minusInfinityWords++;else if(b.kind==="zero_exact_one")zeroWords++;else finiteNonzeroWords++;}
        assert(lower*100n>=99n*denom&&upper*100n<=101n*denom,"mass condition failed");const forced=bs.filter(b=>b.kind==="zero_exact_one").length===1&&bs.filter(b=>b.kind==="negative_infinity_exact_zero").length===2;forced?forcedRows++:strictRows++;
        masses.push({pair:i,owner:pair.identities.owner,node_identity:node.node_identity,path:node.path,row,words:words.slice(row*3,row*3+3),lower_units:lower.toString(),upper_units:upper.toString(),within_99_over100_101_over100:true,forced_emit:forced});
      }
      for(const s of node.scalar_rows){assert(eq(fromNumber(s.current_fee),F(1297036692682703n,1n<<57n)),"saved continuation fee");feeWordsChecked++;const g=s.whole_box_guard,q=s.raw_weights.map(fromNumber),sum=add(q[0],q[1]),normalized=q.map(x=>div(x,sum)),delta=sub(fromNumber(s.increments[1]),fromNumber(s.increments[0]));assert(cmp(sum,zero)>0&&normalized.every(x=>cmp(x,zero)>0)&&!eq(delta,zero),"law positivity");const min=cmp(normalized[0],normalized[1])<0?normalized[0]:normalized[1],d2=mul(delta,delta),loss=a=>div(mul(mul(F(2),a),R),d2),common=sub(min,loss(amp));
        assert(eq(inp(g.original_raw_weight_sum),sum)&&eq(inp(g.increment_difference),delta),"saved law exact comparison");for(let k=0;k<2;k++)assert(eq(inp(g.normalized_real_weights[k]),normalized[k]),"normalized word law");
        assert(eq(inp(g.continuation_width),R)&&eq(inp(g.common_amplitude_upper),amp)&&eq(inp(g.common_coefficient_box_margin),common)&&cmp(common,zero)>0&&g.common_coefficient_box_strict===true,"common box margin");
        assert(eq(inp(g.certificate_bounds[0]),F(-7,20))&&eq(inp(g.certificate_bounds[1]),one),"box bounds");
        const details={};for(const name of ["original","reference"]){const cf=s[name+"_coefficients"].map(fromNumber),p=g.profiles[name];assert(cmp(cf[0],F(1,20))>=0&&cmp(cf[1],zero)>=0&&cmp(cf[2],zero)>=0&&cmp(cf[2],amp)<=0,"coefficient domain");for(const[k,index]of [["rho",0],["cubic",1],["amplitude",2]])assert(eq(inp(p[k]),cf[index]),"profile exact words");const l=loss(cf[2]),m=sub(min,l),f=add(one,cf[0]);assert(eq(inp(p.child_numerator_loss_upper),l)&&eq(inp(p.minimum_child_numerator_lower),m)&&eq(inp(p.implicit_derivative_lower),f)&&cmp(m,zero)>0&&p.strict_monotonicity_proved_on_entire_box===true,"profile box derivative");details[name]={minimum_child_numerator_lower:out(m),implicit_derivative_lower:out(f),contraction_upper:out(div(one,f))};profilesChecked++;}
        for(let k=0;k<3;k++)assert(eq(inp(g.coefficient_difference[k]),sub(fromNumber(s.reference_coefficients[k]),fromNumber(s.original_coefficients[k]))),"coefficient delta");
        guards.push({pair:i,node_identity:node.node_identity,path:node.path,row:s.row,action:s.action,common_coefficient_box_margin:out(common),profiles:details});
      }
    }
  }
  assert(masses.length===168&&guards.length===80&&profilesChecked===160&&forcedRows===128&&strictRows===40,"fixed matrix totals");
  let minLower=denom*2n,maxUpper=0n;for(const m of masses){if(BigInt(m.lower_units)<minLower)minLower=BigInt(m.lower_units);if(BigInt(m.upper_units)>maxUpper)maxUpper=BigInt(m.upper_units);}
  return {schema:"hepta.saved-log-law.root-exact-real-bound.v1",passed:true,source_result_sha256:"99b975018c6e8c9a97a3ff46ca6bebbfe4f0de24cb3ab5b4dc7fa562f44b11ef",arithmetic:"BigInt reduced rational; F64 source words interpreted exactly; no floating exp/log evaluation",Taylor_order:20,tail_first_term:21,tail_ratio_denominator:22,quantization_denominator:denom.toString(),law_scope:"node-local saved log-policy real exponential law; excluded accumulated path logs and full F64 graph rounding",counts:{pairs:4,nodes:84,rows:masses.length,forced_emit_rows:forcedRows,interior_rows:strictRows,finite_nonzero_log_words:finiteNonzeroWords,zero_log_words:zeroWords,negative_infinity_words:minusInfinityWords,unique_words:cache.size,coefficient_gates:guards.length,profiles_checked:profilesChecked,gross_words_in_0_1:grossWordsChecked,continuation_fee_words_checked:feeWordsChecked},global_mass_lower:out(F(minLower,denom)),global_mass_upper:out(F(maxUpper,denom)),word_bounds:[...cache.values()],mass_rows:masses,coefficient_guards:guards};
}
if (process.argv.length !== 4) throw new Error("Usage: node verify_saved_reference.mjs RESULT.json NEW_REPORT.json");
const input = fs.readFileSync(process.argv[2]);
const sha256 = bytes => crypto.createHash("sha256").update(bytes).digest("hex");
if (input.length !== 1225529 || sha256(input) !== "99b975018c6e8c9a97a3ff46ca6bebbfe4f0de24cb3ab5b4dc7fa562f44b11ef") throw new Error("Unexpected retained result identity");
const result = verifySavedReference(JSON.parse(input.toString("utf8")), sha256);
const output = JSON.stringify(result, null, 2) + "\n";
fs.writeFileSync(process.argv[3], output, {encoding:"utf8",flag:"wx"});
console.log(JSON.stringify({passed:result.passed, counts:result.counts, report_bytes:Buffer.byteLength(output), report_sha256:sha256(Buffer.from(output))}));
