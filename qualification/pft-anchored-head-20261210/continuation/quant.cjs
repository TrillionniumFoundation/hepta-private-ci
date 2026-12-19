"use strict";
// Integer lower bound from a nonnegative dual point; integer feasible update for the fixed readout.
const {sha256,encode64,bytes64}=require("./arrays.cjs");
const {seq,dot}=require("./geometry.cjs");
const need=(ok,m)=>{if(!ok)throw Error(m);};
const h=1n<<40n,a=1n<<60n,q=1n<<22n,den=(h*a)**2n;
function verify(source,result,known=null){
 const {H,gap,ids}=source,{labels,multipliers}=result;
 const n=ids.length,d=H[0].length,c=labels.length,y=ids.map(t=>labels.indexOf(t));
 need(y.every(k=>k>=0)&&c===19&&new Set(labels).size===c&&multipliers.length===n,"label map");
 const X=H.map(row=>row.map(v=>BigInt(v*Number(h))));
 const b=gap.map(v=>BigInt(v*Number(h)));
 const C=seq(c).map(()=>seq(n).map(()=>0n));
 let objective=0n;
 for(let i=0;i<n;i++){
   need(multipliers[i].length===c,"dual layout");
   for(let j=0;j<c;j++){
      const z=BigInt(Math.round(multipliers[i][j]*Number(a)));
      need(z>=0n,"dual sign");
      C[y[i]][i]+=z;if(j!==y[i])C[j][i]-=z;objective+=z*b[i];
   }
 }
 const U=C.map(row=>seq(d).map(k=>row.reduce((s,v,i)=>s+X[i][k]*v,0n)));
 const lower=2n*objective*(a*h)-U.reduce((s,row)=>s+row.reduce((r,x)=>r+x*x,0n),0n);
 need(lower>0n,"positive dual bound");
 const align=h*a/q;
 function candidate(k){
    const div=align*(1n<<20n),m=(1n<<20n)+BigInt(k);
    return U.map(row=>row.map(t=>{
       const s=t<0n?-1n:1n;
       return s*((s*t*m+div/2n)/div);
    }));
 }
 function check(Z){
    let best=null,who=null;
    for(let i=0;i<n;i++){
       const values=Z.map(row=>row.reduce((s,z,k)=>s+X[i][k]*z,0n));
       for(let j=0;j<c;j++){
          const diff=values[y[i]]-(j===y[i]?0n:values[j])-b[i]*q;
          if(best===null||diff<best){best=diff;who=[i,j];}
       }
    }
    return {min:best,who};
 }
 function pack(Z){
    const u=new Uint8Array(d*c*4),v=new DataView(u.buffer);
    Z.flat().forEach((x,i)=>{need(x>=-(1n<<24n)&&x<=(1n<<24n),"f32");v.setInt32(4*i,Number(x),true);});
    return u;
 }
 const raw=check(candidate(0));let chosen=null;
 if(known!==null){
    const bytes=bytes64(known.payload);
    need(bytes.length===d*c*4&&sha256(bytes)===known.sha,"artifact");
    const Z=candidate(known.step);
    need(sha256(pack(Z))===known.sha,"weight replay");
    chosen={Z,step:known.step,s:check(Z)};
 }else{
    // A floating-point prefilter only proposes candidates. Acceptance is by exact arithmetic.
    const approx=U.map(row=>row.map(x=>Number(x)/Number(align)));
    for(let k=0;k<=4096;k++){
       const W=approx.map(row=>row.map(t=>Math.round(t*(1+k/2**20))/2**22));
       const promising=H.every((row,i)=>{
         const vals=W.map(w=>dot(w,row));
         return vals[y[i]]-Math.max(0,...vals.filter((_,j)=>j!==y[i]))>=gap[i]-1e-8;
       });
       if(!promising)continue;
       const Z=candidate(k),s=check(Z);
       if(s.min>=0n){chosen={Z,step:k,s};break;}
    }
 }
 need(chosen&&chosen.s.min>=0n,"no accepted update");
 const {Z,step,s}=chosen,u=pack(Z);
 const upper=Z.reduce((v,r)=>v+r.reduce((t,x)=>t+x*x,0n),0n)*align*align;
 need(upper>=lower,"weak duality");
 const ratioCeil=((upper-lower)*1000000000n+lower-1n)/lower;
 const report={n,d,c,step,scale:1+step/2**20,constraints:n*c,labels,lower:String(lower),upper:String(upper),denominator:String(den),
     normLower:Math.sqrt(Number(lower)/Number(den)),normUpper:Math.sqrt(Number(upper)/Number(den)),relativeSquaredGapCeilPPB:Number(ratioCeil),
     rawSlack:String(raw.min),slack:String(s.min),slackDenominator:String(q*h),margin:3+Number(s.min)/Number(q*h),minAt:s.who,
     bytes:u.length,sha:sha256(u),payload:encode64(u)};
 if(known!==null)need(JSON.stringify(report)===JSON.stringify(known),"result mismatch");
 return report;
}
module.exports=verify;
if(require.main===module){
 const fs=require("fs"),base=process.argv[2]+"/",src=require("./archive.cjs");
 const files=src.read(JSON.parse(fs.readFileSync(base+"manifest.json","utf8")),k=>Uint8Array.from(fs.readFileSync(base+k)));
 const results=require("./archive.json").models;
 const output=["70m","1b"].map((name,i)=>{
    const frozen=process.argv[3]==="check"?require("./q22_"+name+".json"):null;
    const z=verify(src.source(files,name),results[i],frozen);
    if(frozen)delete z.payload;
    return z;
 });
 console.log(JSON.stringify(output,null,2));
}
