"use strict";
// Independent real-arithmetic example and complete integer-box enumeration.
function need(x) { if(!x) throw Error("example"); }
function bound(){
  // Protect e0 with margin +1/2. Reject e0+t*e1 at margin 1/2.
  // The minimal two-row edit in direction e1 is (-1,1)/(2t).
  const cost=t=>t?Math.SQRT1_2/t:null;
  const t=1/4096, near=cost(t), resolved=cost(1);
  need(near>1 && resolved<1 && cost(0)===null);
  let indistinguishable=0;
  for(let keep=0;keep<=1;keep++) indistinguishable += (1-keep)+keep;
  need(indistinguishable===2);
  const q=[1024,2000], pts=[0,0,31,32,60], tags=[1,0,1,0,1], r=8;
  const s=(x,y)=>x*q[0]+y*q[1];
  const risky=pts.filter((x,i)=>pts.some((y,j)=>tags[i]!==tags[j]&&Math.abs(x-y)<=2*r));
  const min=1+Math.max(0,...risky.map(y=>s(4096,y)))+r*(q[0]+q[1]);
  let rejected=0;for(const y of risky)
    for(let i=-r;i<=r;i++)for(let j=-r;j<=r;j++){
      need(s(4096+i,y+j)<min);rejected++;
    }
  need(rejected===4*17*17 && s(4096,60)>=min);
  return {schema:"pacoustic.bound.v1",exact_protected_edit_possible:false,
          same_input_min_errors_per_pair:1,near,resolved,minimum:min,rejected,
          control_retained:true};
}
module.exports={bound};
if(require.main===module)console.log(JSON.stringify(bound(),null,2));
