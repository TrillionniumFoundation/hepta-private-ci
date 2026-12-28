"use strict";
function createFourOutputBenchmark(A) {
  const work={rate_calls:0,rate_returns:0,grid_points:0,hjb_points:0,hjb_residuals:0,interval_service_calls:0,interval_service_returns:0};
  let pending=null,lastProfile=null;
  const caps={rate_calls:1000,grid_points:969,hjb_points:9,hjb_residuals:27,interval_service_calls:2};
  function charge(k){A.need(work[k]<caps[k],"four-output cap "+k);work[k]++;}
  const half=A.rat(1n,2n),quarter=A.rat(1n,4n),bestRate=A.rat(7n,8n),a=A.rat(1n,64n);
  const two=A.rat(2n),four=A.rat(4n),sixteen=A.rat(16n);
  function profile(w) {
    charge("rate_calls");A.need(Array.isArray(w)&&w.length===4,"four controls");
    let mass=A.zero,rate=A.zero,square=A.zero;const progress=[];
    for(const x of w){
      A.need(A.cmp(x,A.zero)>=0&&A.cmp(x,A.one)<=0,"simplex coordinate");mass=A.add(mass,x);
      const b=A.sub(x,A.mul(half,A.mul(x,x))),d=A.sub(x,quarter);
      progress.push(b);rate=A.add(rate,b);square=A.add(square,A.mul(d,d));
    }
    A.need(A.equal(mass,A.one),"simplex mass");
    const deficit=A.mul(half,square);
    A.need(A.equal(rate,A.sub(bestRate,deficit)),"rate square identity");
    const row={w,progress,rate,square,deficit};
    lastProfile={w:w.map(A.pack),progress:progress.map(A.pack),rate:A.pack(rate),square:A.pack(square),deficit:A.pack(deficit)};
    work.rate_returns++;return row;
  }
  function grid() {
    const rows=[];pending={kind:"grid",rows};
    for(let i=0;i<=16;i++)for(let j=0;j<=16-i;j++)for(let k=0;k<=16-i-j;k++){
      charge("grid_points");const n=[i,j,k,16-i-j-k],p=profile(n.map(x=>A.rat(BigInt(x),16n)));
      rows.push({n,w:p.w.map(A.pack),progress:p.progress.map(A.pack),rate:A.pack(p.rate),square:A.pack(p.square),deficit:A.pack(p.deficit)});
    }
    A.need(rows.length===969,"complete den16 simplex");pending=null;return rows;
  }
  function profiles(plan) {
    return plan.hjb.controls.map(row=>({name:row.name,...profile(row.w.map(A.read))}));
  }
  function packProfiles(rows){
    return rows.map(x=>({name:x.name,w:x.w.map(A.pack),progress:x.progress.map(A.pack),
      rate:A.pack(x.rate),square:A.pack(x.square),deficit:A.pack(x.deficit)}));
  }
  function hjb(plan,controls) {
    const rows=[];pending={kind:"hjb",rows};
    for(const rawE of plan.hjb.E)for(const rawY of plan.hjb.y){
      charge("hjb_points");const E=A.read(rawE),y=A.read(rawY),row={E:rawE,y:rawY,residuals:[]};rows.push(row);
      const D=A.add(four,A.mul(A.sub(A.one,E),y)),D2=A.mul(D,D);
      const value=A.mobius(E,y);
      const Ly=A.div(A.mul(sixteen,E),D2),HE=A.div(A.mul(A.mul(four,y),A.add(four,y)),D2);
      const fV=A.mul(a,A.mul(value,A.add(value,four)));
      const flowTime=A.mul(A.mul(four,a),A.mul(E,HE));
      const Vt=A.neg(A.add(flowTime,A.mul(bestRate,Ly)));
      Object.assign(row,{value:A.pack(value),D:A.pack(D),F_y:A.pack(Ly),F_E:A.pack(HE),driver:A.pack(fV),
        flow_time_derivative:A.pack(flowTime),V_t:A.pack(Vt)});
      for(const p of controls){
        charge("hjb_residuals");
        const residual=A.add(A.add(Vt,A.mul(Ly,p.rate)),fV);
        row.residuals.push({control:p.name,rate:A.pack(p.rate),residual:A.pack(residual)});
      }
    }
    pending=null;return rows;
  }
  function roots(plan,controls) {
    const row={E:null,best:null,vertex:null,regret:null,comparison_bounds:null};
    pending={kind:"root",row,stage:"E"};
    const uniform=controls.find(x=>x.name==="uniform"),vertex=controls.find(x=>x.name==="vertex");
    const E=A.exponential(A.rat(1n,16n));row.E=A.packInterval(E);
    for(const [key,p] of [["best",uniform],["vertex",vertex]]){
      pending.stage=key;const G=A.sub(p.rate,two);
      charge("interval_service_calls");
      const value=A.flow(plan.root.held_P_q32,plan.root.duration,[G,G]);
      row[key]={q:p.progress.map(A.pack),terminal:A.pack(G),value:A.packInterval(value)};
      work.interval_service_returns++;
    }
    const best=row.best.value.map(A.read),other=row.vertex.value.map(A.read);
    const gap=[A.sub(best[0],other[1]),A.sub(best[1],other[0])],D=vertex.deficit;
    A.need(A.cmp(gap[0],A.zero)>0,"strict vertex regret");
    row.regret=A.packInterval(gap);row.D=A.pack(D);
    row.comparison_bounds=[A.pack(A.div(D,E[1])),A.pack(A.mul(D,E[1]))];
    pending=null;return row;
  }
  return {grid,profiles,packProfiles,hjb,roots,snapshot:()=>({...work}),failurePrefix:()=>({pending,last_returned_profile:lastProfile})};
}
return {createFourOutputBenchmark};
