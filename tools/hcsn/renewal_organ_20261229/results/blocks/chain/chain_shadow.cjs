// Integers are Q8 ticks. side = 0.1524. 0.9*side*256 = 35.11296.
function keep(a,b){
 if(a.every((v,i)=>v===b[i]))return true;
 let x=Math.floor(3*a[0]/128),z=Math.floor(3*a[2]/128);
 for(let i of [x,x+1])for(let j of [z,z+1]){
  const sq=(p,e)=>p.reduce((s,v,k)=>s+Math.max(0,Math.min(2000000,
     Math.abs(v*46875-[i*2000000,1200000,j*2000000][k])+e))**2,0);
  for(let r of [1828800,914400])
   if(sq(a,-12)<=r*r+10000&&sq(b,12)>r*r-10000)return false
 }
 return true
}
const near=(a,b)=>a.every((v,i)=>Math.abs(v-b[i])<=35);
const P=x=>[x,26,0];
function must(ok,n){if(!ok)throw Error(n)}
function valid(p){return p.length===3&&p.every(u=>Number.isInteger(u)&&Math.abs(u)<=4096)}
const free=(B,i,p)=>B.every((v,j)=>i===j||!near(v,p));
// Shadow ledger, Q8 commands [slot,x,y,z]. A refused proposal makes no mutation.
// Policy inference must be on the caller's own prefix and board, using independent caches.
function step(S,a,proposals){
 const [i,...p]=a,O=S.old,N=S.new;
 must(Number.isInteger(i)&&i>=0&&i<O.length&&O.length===N.length&&valid(p),'old');
 const chosen=[...proposals,a].find(([j,...q])=>j===i&&valid(q)&&keep(p,q)&&free(N,i,q));
 if(!chosen)return null;
 const q=chosen.slice(1);
 return {old:O.map((v,j)=>i===j?p:v),new:N.map((v,j)=>i===j?q:v),cmd:chosen.slice()}
}
// Greatest static +x one-tick policy on x in [-256,256], y=26, z in Z.
// Every allowed command may occur in arbitrary order. All slots have the same policy.
function compile(Z,initial,permit=()=>true){
 const sorted=[...new Set(Z)].sort((u,v)=>u-v),n=sorted.length;
 must(initial.every(valid)&&sorted.every(z=>valid([0,26,z]))&&n>0,'contract');
 const id=new Map(sorted.map((v,i)=>[v,i]));
 const hood=sorted.map(z=>[sorted.findIndex(v=>v>=z-35),sorted.findLastIndex(v=>v<=z+35)+1]);
 const B=new Map();let count=0,legal=0;
 for(let x=256;x>=-256;x--){
  let allowed=new Uint8Array(n),r=B.get(x+36),fail=new Int32Array(n+1);
  if(r)for(let i=0;i<n;i++)fail[i+1]=fail[i]+(1-r[i]);
  if(x<256)for(let i=0;i<n;i++){
    const z=sorted[i],p=[x,26,z],q=[x+1,26,z];
    if(!permit(x,z)||!keep(p,q))continue;
    legal++;
    if(initial.some(v=>!near(v,p)&&near(v,q)))continue;
    let [l,h]=hood[i];
    if(r&&fail[h]>fail[l])continue;
    allowed[i]=1;count++;
  }
  B.set(x,allowed)
 }
 function map(a){
  const [i,x,y,z]=a;
  must(Number.isInteger(i)&&i>=0&&i<initial.length&&B.has(x)&&y===26&&id.has(z),'outside command contract');
  return [i,x+B.get(x)[id.get(z)],y,z]
 }
 return {map,count,legal}
}
function verify(){
 let checks=0;const ok=(x,n)=>{must(x,n);checks++};
 const B=[P(-128),P(128)],S={old:B,new:B};
 const first=step(S,[0,...P(1)],[[0,...P(2)]]);
 ok(first.cmd[1]===2,'first');
 const next=b=>[1,...P(b[0][0]+80)];
 const a=next(first.old),b=next(first.new);
 const hit=(p,i,j)=>Math.hypot(p[0]/256-i/6,p[1]/256-.1,p[2]/256-j/6)<=.1524;
 ok(a[1]===81&&b[1]===82&&hit(a.slice(1),1,0)&&!hit(b.slice(1),1,0),'feedback loss');
 ok(keep(b.slice(1),b.slice(1))&&!keep(a.slice(1),b.slice(1)),'different histories');
 const second=step(first,a,[b]);
 ok(second.cmd[1]===81,'repaired feedback');
 const v=[1,...P(37)];
 ok(free(first.old,1,P(37))&&!free(first.new,1,P(37))&&step(first,v,[])===null,'unsafe fallback');
 ok(step(first,v,[[1,...P(38)]]).cmd[1]===38,'sibling repair');
 let delta=[0,0,0,0,0];
 for(let y=-9;y<=61;y++)for(let z=-35;z<=35;z++){
   let q=[37,y,z];ok(!near(q,P(1))&&near(q,P(2)),'shell');
   let d=delta.findIndex((_,u)=>[u,-u].some(e=>keep(q,[38,26,z+e])));
   ok(d>=0&&!near(P(2),[38,26,z]),'shell repair');delta[d]++
 }
 const q=[37,26,6],G=[[0,0],[1,0],[1,1]];
 ok(keep(P(1),P(3))&&!near(q,P(1))&&near(q,P(3))&&G.every(g=>hit(q,...g)),'two tick trap');
 // Exact radius in ticks = 39.0144. Every hit on G[0] belongs to this enclosing cube.
 let simultaneous=0,clear=0;
 const exact=(u,i,j)=>(46875*u[0]-2000000*i)**2+(46875*u[1]-1200000)**2+
        (46875*u[2]-2000000*j)**2<=1828800**2;
 for(let x=-39;x<=39;x++)for(let y=-13;y<=64;y++)for(let z=-39;z<=39;z++){
   let u=[x,y,z];if(!G.every(g=>exact(u,...g)))continue;
   simultaneous++;if(!near(u,P(3)))clear++;
 }
 ok(simultaneous>0&&clear===0,'no compatible Q8 repair');
 const examples=[];
 for(let Z of [Array.from({length:513},(_,i)=>i-256),Array.from({length:13},(_,i)=>Math.round((i-6)*128/3))]){
   const init=[P(0),P(128),P(-128)];
   const C=compile(Z,init);
   let edges=0,kept=0,naiveLoss=0;
   for(let x=-256;x<256;x++)for(let z of Z){
    let cmd=C.map([0,x,26,z]),p=[x,26,z],q=cmd.slice(1);
    if(q[0]===x)continue;
    kept++;
    ok(keep(p,q)&&init.every(u=>near(u,p)||!near(u,q)),'local & initial');
    if(x+36<=256)for(let w of Z)if(Math.abs(w-z)<=35){
       edges++;
       ok(C.map([1,x+36,26,w])[1]===x+37,'critical edge');
       if(near(q,[x+36,26,w]))naiveLoss++;
    }
   }
   ok(kept===C.count&&edges===naiveLoss,'all active edges');
   examples.push({z_values:Z.length,addresses:513*Z.length,local:C.legal,closed:kept,critical_edges:edges});
 }
 const C13=Array.from({length:13},(_,i)=>Math.round((i-6)*128/3));
 const M=compile(C13,B),V=compile(C13,B,x=>x!==37);
 const xs=Array.from({length:8},(_,j)=>1+36*j);
 ok(xs.every(x=>M.map([0,...P(x)])[1]===x+1),'transitive closure');
 ok(V.map([0,...P(1)])[1]===1,'missing successor veto');
 let choices=0;
 for(let k=0;k<256;k++){
   const u=xs.map((x,i)=>P(x+((k>>i)&1)));
   if(u.every((a,i)=>keep(P(xs[i]),a)&&B.every(v=>near(v,P(xs[i]))||!near(v,a))&&
       u.every((b,j)=>i===j||!near(a,b))))choices++;
 }
 ok(choices===9,'exhaust short chain');
 const t=P(-38),atGoal=(x,y)=>Math.hypot(...x.map((v,i)=>v-y[i]))<=39.0144;
 ok(atGoal(P(1),t)&&!atGoal(P(2),t),'final off-grid');
 return {checks,choices,off_grid_final_ticks:[39,40],anchor:[a[1],b[1],second.cmd[1]],fallback:[36,35,36],
    one_step_by_abs_z_shift:delta,two_tick:{simultaneous,clear},examples}
}
if(typeof module!=='undefined'&&typeof require!=='undefined'){
 module.exports={compile,step,keep,verify};
 if(require.main===module)console.log(JSON.stringify(verify(),null,1));
}
