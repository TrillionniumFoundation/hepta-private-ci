"use strict";
function utf8(s){const a=[];for(const c of s){const n=c.codePointAt(0);if(n<128)a.push(n);else if(n<2048)a.push(192|(n>>6),128|(n&63));else if(n<65536)a.push(224|(n>>12),128|((n>>6)&63),128|(n&63));else a.push(240|(n>>18),128|((n>>12)&63),128|((n>>6)&63),128|(n&63));}return new Uint8Array(a);}function hashBytes(input){const K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];const n=input.length,p=new Uint8Array(Math.ceil((n+9)/64)*64);p.set(input);p[n]=128;let bits=BigInt(n)*8n;for(let j=0;j<8;j++){p[p.length-1-j]=Number(bits&255n);bits>>=8n;}const h=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19],w=new Uint32Array(64);const rr=(v,n)=>(v>>>n)|(v<<(32-n));for(let at=0;at<p.length;at+=64){for(let j=0;j<16;j++)w[j]=(p[at+4*j]<<24)|(p[at+4*j+1]<<16)|(p[at+4*j+2]<<8)|p[at+4*j+3];for(let j=16;j<64;j++){const x=w[j-15],y=w[j-2];w[j]=(w[j-16]+(rr(x,7)^rr(x,18)^(x>>>3))+w[j-7]+(rr(y,17)^rr(y,19)^(y>>>10)))>>>0;}let[a,b,c,d,e,f,g,z]=h;for(let j=0;j<64;j++){const t1=(z+(rr(e,6)^rr(e,11)^rr(e,25))+((e&f)^(~e&g))+K[j]+w[j])>>>0,t2=((rr(a,2)^rr(a,13)^rr(a,22))+((a&b)^(a&c)^(b&c)))>>>0;z=g;g=f;f=e;e=(d+t1)>>>0;d=c;c=b;b=a;a=(t1+t2)>>>0;}[a,b,c,d,e,f,g,z].forEach((v,j)=>h[j]=(h[j]+v)>>>0);}return h.map(x=>x.toString(16).padStart(8,"0")).join("");}function pin(s){const b=utf8(s);return{bytes:b.length,sha256:hashBytes(b),lines:s.split("\n").length-(s.endsWith("\n")?1:0)};}

// Reconstructed portable replay of the earlier one-off saved-field calculation.
// It authenticates the full saved document, then consumes only primary/support fields.
function replay_saved_point_penalty(raw) {
  if(typeof raw!=="string"||raw.length>400000)throw Error("input_text_cap");
  const identity=pin(raw);
  if(identity.bytes!==364947||identity.sha256!=="6af89554d0b5b4ef92509cfb9096683513726ab2253b8ffa451c14a5c0f05662")throw Error("fixed_endpoint_pin");
  const j=JSON.parse(raw);
  if(j.schema!=="hepta.same-mu.saved-endpoint-actual-document.v1"||j.computed!==true||
     j.first_error!==null||j.source_input_closure_passed!==true)throw Error("endpoint_completion");
  const a=j.audit,work={rational_ops:0,comparisons:0,gcd_steps:0,max_integer_bits:0};
  if(a.populations.primary!==1078||a.populations.constraints!==512||
     a.epsilon[0]!==1||a.epsilon[1]!==512)throw Error("fixed_populations");
  function ck(n){const b=(n<0n?-n:n).toString(2).length;work.max_integer_bits=Math.max(work.max_integer_bits,b);if(b>512)throw Error("bit_cap");return n;}
  function q(n,d){ck(n);ck(d);if(d<=0n)throw Error("positive_denominator");let u=n<0n?-n:n,v=d;while(v){const r=u%v;u=v;v=r;if(++work.gcd_steps>1000)throw Error("gcd_cap");}return[n/u,d/u];}
  const hex=s=>{if(typeof s!=="string"||!/^(-)?0x[0-9a-f]+$/.test(s))throw Error("hex");return s[0]==="-"?-BigInt(s.slice(1)):BigInt(s);};
  const read=p=>{if(!Array.isArray(p)||p.length!==2)throw Error("pair");return q(hex(p[0]),hex(p[1]));};
  function op(a,b,sign){if(++work.rational_ops>100)throw Error("rational_cap");return q(ck(ck(a[0]*b[1])+BigInt(sign)*ck(b[0]*a[1])),ck(a[1]*b[1]));}
  function compare(a,b){if(++work.comparisons>100)throw Error("comparison_cap");return ck(ck(a[0]*b[1])-ck(b[0]*a[1]));}
  const keys=["moment_eta5","negative_quality","pixel","mac_over_18000"];
  const initial=read(a.primary.initial_moment),final=read(a.primary.final_moment);
  let V=[0n,1n],maximizing_column=null;
  for(const k of keys){const v=read(a.support[k].maximum);if(compare(v,V)>0n){V=v;maximizing_column=k;}}
  if(V[0]<=0n||initial[0]<=0n||final[0]<=0n)throw Error("expected_positive_values");
  const improvement=op(initial,final,-1),change=op(op(final,V,1),initial,-1);
  ++work.rational_ops;
  const threshold=q(ck(improvement[0]*V[1]),ck(improvement[1]*V[0]));
  if(compare(threshold,[1n,1n])<=0n||change[0]>=0n)throw Error("actual_fixed_point_claim");
  const enc=p=>p.map(String);
  return {schema:"ndu.same-mu.saved-point-penalty-replay.v1",identity,
    consumed_fields:["audit.primary.initial_moment","audit.primary.final_moment",...keys.map(k=>"audit.support."+k+".maximum")],
    Gamma:["1","1"],V:enc(V),maximizing_column,
    primary_improvement:enc(improvement),penalty_change_relative_baseline:enc(change),
    two_fixed_point_tie_Gamma:enc(threshold),work,
    scope:"Exact saved-table comparison only; no 512-vertex rescan, no model/AD/exp/log/LP/H",
    global_penalty_threshold:null,lambda_star:null,terminal_lambda:null,
    new_model:0,new_AD:0,new_exp:0,new_log:0,new_LP:0,new_H:0};
}
