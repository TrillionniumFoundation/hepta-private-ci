'use strict';
const {encode,decode,scan}=require('./packet_distance_sync.cjs');
const ok=(t,msg)=>{if(!t)throw Error(msg);};
const tag7=[0,1,2,3,2,1,0];
const eq=(u,v)=>u.length===v.length&&u.every((x,j)=>x===v[j]);
// Enumerate distinct alignments of one received window to a clean stream.
// A nonnegative index is an original symbol, -1 is an arbitrary insertion.
// A leading deletion is redundant under unknown phase; keep minimum cost.
function paths(n) {
  const seen=new Map();
  function visit(pos,cost,path){
    if(path.length===n){
      const key=path.join(',');
      if(!seen.has(key)||seen.get(key).cost>cost)seen.set(key,{cost,path});
      return;
    }
    visit(pos+1,cost,path.concat(pos));
    if(cost<2){
      visit(pos+1,cost+1,path);
      visit(pos,cost+1,path.concat(-1));
    }
  }
  for(let start=0;start<n;start++)visit(start,0,[]);
  return [...seen.values()];
}
function certify(tag,k) {
  const n=tag.length,P=paths(n);
  const cyclic=tag.slice(1).map((_,shift)=>tag.reduce((z,x,i)=>z+(x!==tag[(i+shift+1)%n]),0));
  function run(budget){
    const stats=Array.from({length:budget+1},()=>({total:0,reject:0,witness:0,gap:0}));
    for(const {cost,path} of P){
      if(cost>budget)continue;
      const s=budget-cost;
      const m=path.reduce((count,x,j)=>count+(x!==-1&&tag[x%n]!==tag[j]),0);
      const aligned=[0,1,2].map(frame=>path.reduce((count,x,j)=>count+(x===frame*n+j),0));
      const r=stats[cost]; r.total++;
      if(m>1+s)r.reject++;
      else if(Math.max(...aligned)-(1+s-m)>=k)r.witness++;
      else r.gap++;
    }
    return stats;
  }
  return {cyclic,paths:P.length,one:run(1),two:run(2)};
}
function distance(fn,n,k) {
  const C=Array.from({length:1017},(_,i)=>fn(i+1));
  const counts={};
  for(let a=1;a<C.length;a++)for(let b=0;b<a;b++){
    let d=0;
    for(let j=0;j<n;j++)d+=C[a][j]!==C[b][j];
    counts[d]=(counts[d]||0)+1;
    ok(d>=n-k+1,'minimum distance');
  }
  return counts;
}
function testWords(){
  let single=0,double=0,clean=0;
  for(let a=1;a<=1017;a++){
    const c=encode(a),w=c.slice();
    ok(c.every((x,i)=>(x>>3)===tag7[i])&&decode(w)?.address===a&&!decode(w).changed,'clean');
    clean++;
    for(let i=0;i<7;i++){
      for(let dx=1;dx<=31;dx++){
        w[i]=c[i]^dx;
        const r=decode(w);
        ok(r?.address===a&&r.changed,'single');single++;
        for(let j=0;j<i;j++){
          for(let dy=1;dy<=31;dy++){
            w[j]=c[j]^dy;
            ok(decode(w)===null,'double');double++;
          }
          w[j]=c[j];
        }
      }
      w[i]=c[i];
    }
  }
  ok(single===1017*7*31&&double===1017*21*31*31,'coverage');
  return {clean,single,double};
}
// Optional 6-word comparison. Two radix-10 digits and one radix-11 digit.
// Interpolate a polynomial of degree <=2 through points 0,4,1 (mod 11).
const tag6=[0,1,2,2,0,1],base6=[0,10,21];
const mod=n=>((n%11)+11)%11;
function inv(z){for(let u=1;u<=10;u++)if(mod(u*z)===1)return u;throw Error('zero');}
function lagrange(points,t){
  return points.map(i=>{
    let a=1;
    for(const j of points)if(j!==i)a=mod(a*(t-j)*inv(i-j));
    return a;
  });
}
const cols=[0,4,1],matrix=tag6.map((_,t)=>lagrange(cols,t));
function six(a) {
  if(!Number.isInteger(a)||a<1||a>1017)throw Error('domain');
  const d=[a%10,Math.floor(a/10)%10,Math.floor(a/100)];
  return matrix.map((row,i)=>base6[tag6[i]]+mod(row[0]*d[0]+row[1]*d[1]+row[2]*d[2]));
}
const tries=[0,1,2,3].map(omit=>{
  const p=[0,1,2,3].filter(x=>x!==omit);
  return {p,mat:cols.map(j=>lagrange(p,j))};
});
function decode6(w){
  if(w.length!==6)return null;
  for(const {p,mat} of tries){
    const v=p.map(j=>w[j]-base6[tag6[j]]);
    const d=mat.map(row=>mod(row[0]*v[0]+row[1]*v[1]+row[2]*v[2]));
    if(d[0]>=10||d[1]>=10)continue;
    const addr=d[0]+10*d[1]+100*d[2];
    if(addr<1||addr>1017)continue;
    if(six(addr).reduce((n,z,j)=>n+(z!==w[j]),0)<=1)return addr;
  }
  return null;
}

// Development sweep: corrupt just a designated frame, with clean neighbors.
// Insertions at the same gap may be arbitrary and ordered.
function streams(){
  const ids=[35,16,3,67,1017,42],lead=encode(ids[0]),mid=encode(ids[1]),tail=ids.slice(2).flatMap(encode);
  const clean=ids.flatMap(encode);
  for(let cut=0;cut<7;cut++)ok(eq(scan(clean.slice(cut)).map(p=>p.address),ids.slice(cut?1:0)),'start phase');
  const ops=[];
  for(let i=0;i<=7;i++){
    for(let v=0;v<32;v++)ops.push({i,type:'I',v});
    if(i<7){
      ops.push({i,type:'D'});
      for(let v=0;v<32;v++)if(v!==mid[i])ops.push({i,type:'S',v});
    }
  }
  const bins={};let scans=0;
  function trial(a,b){
    const key=b?[a.type,b.type].sort().join(''):a.type;
    if(!bins[key])bins[key]={patterns:0,targetLost:0,nextLost:0};
    bins[key].patterns++;
    const m=mid.slice();
    for(const op of b?[b,a]:[a]){
      if(op.type==='I')m.splice(op.i,0,op.v);
      else if(op.type==='D')m.splice(op.i,1);
      else m[op.i]=op.v;
    }
    for(const cut of [0,4]){
      const s=lead.slice(cut).concat(m,tail),out=scan(s).map(p=>p.address);
      scans++;
      let index=-1;
      for(const x of out){
        const j=ids.indexOf(x);ok(j>index,'wrong, duplicate, or out of order');index=j;
      }
      if(!out.includes(16))bins[key].targetLost++;
      if(!out.includes(3))bins[key].nextLost++;
      ok(eq(out.slice(-3),ids.slice(-3)),'still out of phase after next frame');
      if(key==='S')ok(out.includes(16),'single in a stream');
      if(key==='SS')ok(!out.includes(16),'double in a stream');
    }
  }
  for(const a of ops){
    trial(a,null);
    for(const b of ops){
      if(a.i>b.i||(a.i===b.i&&a.type!=='I'))continue;
      trial(a,b);
    }
  }
  const counterfeit=lead.concat(encode(512),tail);
  const repeated=lead.concat(lead,tail);
  ok(scan(counterfeit)[1].address===512&&scan(repeated)[1].address===35,'protocol limits');
  return {ids,cleanStartingPhases:7,editCutOffsets:[0,4],scans,bins};
}
function verify(){
  const seven=certify(tag7,4),sixCert=certify(tag6,3);
  ok(seven.cyclic.every(d=>d===6)&&seven.two.every(o=>o.gap===0),'7-word synchronization');
  ok(sixCert.one.every(o=>o.gap===0)&&sixCert.cyclic.every(x=>x>=4),'6-word synchronization');
  const sent=six(16).concat(six(3)),after=sent.filter((_,i)=>i!==2&&i!==5);
  const wrong=decode6(after.slice(0,6));
  ok(wrong===36,'six-word two-delete witness');
  for(let a=1;a<=1017;a++)ok(decode6(six(a))===a,'six-word base');
  const triple=encode(1);let n=0;
  encode(2).forEach((w,j)=>{if(w!==triple[j]&&n<3){triple[j]=w;n++;}});
  ok(n===3&&decode(triple)?.address===2,'three substitutions');
  return {seven:{proof:seven,distances:distance(encode,7,4),words:testWords(),streams:streams(),
      vectors:[1,16,35,67,511,512,1017].map(a=>({address:a,sent:encode(a)})),tripleFrom1:triple},
    shorter:{proof:sixCert,distances:distance(six,6,3),twoDeletes:{sent,after,wrong,wrongWord:six(wrong)}}};
}
console.log(JSON.stringify(verify(),null,2));
