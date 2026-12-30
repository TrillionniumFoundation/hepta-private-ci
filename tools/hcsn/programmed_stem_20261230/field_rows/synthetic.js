'use strict';
// Independent V8 experiment. Synthetic graph matches only the four counts in SCALE.json.
const N=43434,S=38286,rev=97521,one=36061,width=128*3,empty=Object.freeze([]);
function ok(condition){if(!condition)throw new Error('synthetic invariant')}
function addr(a,t){return 3*(a-1)+t}
function sorted(v){return Object.freeze([...new Set(v)].sort((a,b)=>a-b))}
function initial(){
  const rows=Array.from({length:3*N},()=>[]);
  for(let j=0;j<rev;j++){
    const a=j%S+1,b=j%(S+1)+1;
    rows[addr(a,0)].push(b);rows[addr(b,1)].push(a)
  }
  for(let j=0;j<one;j++)rows[addr(j+1,2)].push((j+3)%N+1);
  let pages=[];
  for(let j=0;j<rows.length;j+=width)pages.push(Object.freeze(rows.slice(j,j+width).map(x=>x.length?sorted(x):empty)));
  return Object.freeze(pages);
}
function row(v,k){return v[Math.floor(k/width)][k%width]}
const direction=[1,11,4];
function validate(v){
  let n=0,e=0,b=0;
  for(let k=0;k<3*N;k++){
    const t=k%3,rr=row(v,k),u=Math.floor(k/3)+1;
    if(rr.length)n++;
    let last=0;
    for(const w of rr){
      ok(Number.isInteger(w)&&w<=N&&w>last);last=w;
      if(t!==2)ok(row(v,addr(w,1-t)).includes(u));
      e++;if(t!==1)b++;
    }
  }
  return {rows:n,arcs:e,forward:b,nodes:N}
}
// Same compact little-endian layout as the v9 path program. No HIA is run here.
function flatten(v){
  const bytes=(N+1)*8,table=new DataView(new ArrayBuffer(bytes));
  let nr=1,ne=1;
  for(const p of v)for(const r of p)if(r.length){nr++;ne+=r.length}
  const rows=new DataView(new ArrayBuffer(8*nr)),targets=new DataView(new ArrayBuffer(2*ne+6));
  let l=1,b=1;
  for(let i=1;i<=N;i++){
    const s=l;
    for(const t of [0,2,1]){
      const r=row(v,addr(i,t));
      if(r.length){
        const from=b;for(const w of r)targets.setUint16(2*b++,w,true);
        rows.setUint32(8*l,from+((b&255)*16777216),true);
        rows.setUint32(8*l+4,(b>>8)+(direction[t]<<16),true);l++;
      }
    }
    if(l!==s){table.setUint32(8*i,s,true);table.setUint32(8*i+4,l,true)}
  }
  ok(l===nr&&b===ne);
  return [table,rows,targets].map(x=>new Uint8Array(x.buffer))
}
function decode(buf,i,t){
  const dir=new DataView(buf[0].buffer),rows=new DataView(buf[1].buffer),targets=new DataView(buf[2].buffer);
  const j=dir.getUint32(i*8,true),z=dir.getUint32(i*8+4,true);
  for(let k=j;k<z;k++){
    if(rows.getUint16(k*8+6,true)!==direction[t])continue;
    const lo=rows.getUint32(k*8,true)&16777215,hi=rows.getUint32(k*8+3,true)&16777215;
    return Array.from({length:hi-lo},(_,x)=>targets.getUint16((lo+x)*2,true));
  }
  return empty;
}
function equal(x,y){return x.length===y.length&&x.every((v,j)=>v===y[j])}
function ops(parent,drop,put){
  const plan=new Map();
  function update(k,w,sign){
    if(!plan.has(k))plan.set(k,new Map());
    const req=plan.get(k);
    ok(!req.has(w)||req.get(w)===sign);req.set(w,sign)
  }
  for(let side=0;side<2;side++)for(const [a,t,b] of (side?put:drop)){
    ok([a,b].every(x=>Number.isInteger(x)&&x>=1&&x<=N)&&(t===0||t===2));
    update(addr(a,t),b,side);if(t===0)update(addr(b,1),a,side);
  }
  let affected=new Map(),seen=0;
  for(const [k,req] of plan){
    const prev=row(parent,k),v=new Set(prev);seen+=prev.length;
    for(const [w,sign] of req)if(sign)v.add(w);else v.delete(w);
    const next=sorted([...v]);
    if(!equal(next,prev))affected.set(k,next);
  }
  return {affected,seen};
}
function publish(parent,obliged,proposal){
  ok(proposal.size===obliged.size);
  let touched=new Map();
  for(const [k,truth] of obliged){
    ok(proposal.has(k)&&equal(truth,proposal.get(k)));
    const j=Math.floor(k/width);
    if(!touched.has(j))touched.set(j,parent[j].slice());
    touched.get(j)[k%width]=truth;
  }
  const result=parent.slice();
  for(const [j,p] of touched)result[j]=Object.freeze(p);
  return Object.freeze(result);
}
function checkAll(parent,child,expected){
  let checks=0;
  for(let k=0;k<3*N;k++){
    const a=expected.has(k)?expected.get(k):row(parent,k);
    ok(equal(a,row(child,k)));checks+=a.length
  }
  return checks;
}
function run(){
  const root=initial(),shape=validate(root),r=flatten(root);
  ok(shape.forward===133582&&shape.rows===112634&&shape.arcs===231103&&shape.nodes===N);
  const report={schema:'synthetic-count-matched-v1',shape,bytes:r.map(b=>b.length),groups:{}};
  for(const [key,d,a] of [['replace',983,986],['rename',200,200],['remove',295,0]]){
    const del=Array.from({length:d},(_,j)=>j%3?[j+1,0,j+1]:[j+1,2,j+4]);
    const put=Array.from({length:a},(_,j)=>j%3?[j+1,0,N-j]:[j+1,2,N-j]);
    const {affected,seen}=ops(root,del,put),proposal=new Map(affected);
    const child=publish(root,affected,proposal),full=checkAll(root,child,affected);
    const after=validate(child),p=flatten(child);ok(full===after.arcs);
    ok(after.forward===shape.forward-d+a);
    let unchanged=0,checks=0,changed=0,assertions=0;
    for(let k=0;k<3*N;k++){
      const i=Math.floor(k/3)+1,t=k%3,v=row(child,k);
      if(!affected.has(k)){ok(v===row(root,k));unchanged++}else changed++;
      ok(equal(v,decode(p,i,t))&&equal(row(root,k),decode(r,i,t)));checks+=2;
    }
    const attack=new Map(proposal);attack.set(addr(one,2),[1]);
    const first=[...affected.keys()][0],broken=new Map(proposal);broken.delete(first);
    const tamper=new Map(proposal);tamper.set(first,[0]);
    for(const bad of [attack,broken,tamper]){
      try{publish(root,affected,bad)}catch{assertions++}
    }
    ok(assertions===3);
    // With arbitrary untrusted child images, merely checking the required coordinates would miss this.
    const rogue=publish(child,new Map([[addr(one,2),[1]]]),new Map([[addr(one,2),[1]]]));
    ok(validate(rogue).forward===after.forward);
    for(const [k,v] of affected)ok(equal(row(rogue,k),v));
    try{checkAll(root,rogue,affected)}catch{assertions++}
    ok(assertions===4);
    const shared=child.filter((page,j)=>page===root[j]).length;
    const copies=child.reduce((s,page,j)=>s+(page===root[j]?0:page.length),0);
    report.groups[key]={del:d,add:a,rows:changed,unchanged_slots:unchanged,shared_pages:shared,
        copied_pointer_slots:copies,old_elements_scanned:seen,whole_new_targets:full,decode_checks:checks,
        blocked_proposals:3,forged_image_passes_partial_and_structure:true,after};
  }
  return report;
}
if(typeof module!=='undefined'&&typeof require!=='undefined'&&require.main===module)
  console.log(JSON.stringify(run()));
