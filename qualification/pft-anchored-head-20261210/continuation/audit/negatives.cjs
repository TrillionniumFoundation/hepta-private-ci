"use strict";
// Prefix replay on archived, unchanged hidden states. Analysis code, not a live router.
const Q = 1<<24;
const round = x => Math.sign(x)*Math.floor(Math.abs(x)+0.5);
const count = (n,f)=>Array.from({length:n},(_,j)=>f(j));
function distance(x,y,limit=Infinity){
  let d=0;
  for(let j=0;j<512;j++){
    const z=x[j]-y[j]; d+=z*z;
    if(d>limit) break; // Only used by a <= limit predicate.
  }
  return d;
}
function mean(H,ids){
  return count(512,j=>ids.reduce((s,i)=>s+H[i][j],0)/ids.length);
}
function open(head,first){
  const W=head.W.map(r=>r.map(BigInt));
  return (h,center=head.mu)=>{
    const x=count(512,j=>h[j]-center[j]);
    const n=first?16:Math.sqrt(x.reduce((s,v)=>s+v*v,0));
    if(!Number.isFinite(n)||n===0) throw Error("invalid scale");
    const u=x.map(v=>BigInt(round((v/n)*Q)));
    if(u.some(v=>v< -134217728n || v>134217728n)) throw Error("feature");
    const logits=W.map(w=>{
      let s=0n;
      for(let j=0;j<512;j++) s+=w[j]*u[j];
      const a=Number(s/16777216n);
      if(Math.abs(a)>8*Q) throw Error("logit");
      return a;
    });
    const top=logits.indexOf(Math.max(...logits));
    const gap=logits[top]-Math.max(...logits.filter((_,j)=>j!==top));
    const ans={id:gap>0?head.labels[top]:-1,gap};
    if(first){
       const range=BigInt(logits[top]-Math.min(...logits)),n=BigInt(logits.length);
       const total=logits.reduce((s,v)=>s+BigInt(v),0n);
       const energy=n*logits.reduce((s,v)=>s+BigInt(v)**2n,0n)-total*total;
       ans.majority=(n*range*range>energy);
       ans.strict=(2n*n*range*range>3n*energy);
       ans.fraction=energy>0n?Number(n*range*range)/Number(2n*energy):0;
    }
    return ans;
  };
}
function prepare({g,groups,first,old,ext,heads}){
  const [gate,start,next,alt]=heads.map((h,i)=>open(h,i===1||i===3));
  const [lib,fiber,probe,pool]=ext;
  const panels=[["A",0],["B",61],["C",122]].map(([k,o])=>[k,first.map(i=>g.h[o+i])]);
  panels.push(["guard",g.h.slice(183)],["other40",old],["stdlib",lib],["fiber",fiber],["probe",probe],
    ["natural",pool.slice(0,2048)],["uniform",pool.slice(2048,2816)],
    ["repeat",pool.slice(2816,3584)],["alternating",pool.slice(3584,4352)],["fresh",pool.slice(4352)]);
  const ids=panels.flatMap(([k,a])=>a.map(()=>k));
  const H=panels.flatMap(([,a])=>a.map(x=>Float32Array.from(x)));
  const indices=H.map((_,i)=>i);
  if(H.length!==5506) throw Error("shape");
  const truth=[0,61,122].flatMap(o=>first.map(i=>g.lab[o+i]));
  const tail=[0,61,122].flatMap(o=>groups.map(t=>t.slice(1).every(i=>
    gate(g.h[o+i]).id===1 && next(g.h[o+i]).id===g.lab[o+i])));
  const R2=Math.max(...H.slice(0,16).flatMap(x=>H.slice(0,16).map(y=>distance(x,y))));
  const limit=4*R2, radius=heads[0].s;
  const gates=H.map(h=>gate(h));
  if(gates.some(v=>v.gap===0))throw Error("gate tie");
  const pass=gates.map(x=>x.id===1), eligible=indices.filter(i=>pass[i]);
  const shift=H.map(h=>Math.sqrt(distance(h,heads[1].mu)));
  const near=H.map(()=>[]), coincident=H.map(()=>[]);
  let edges=0,zero=0;
  for(let r=0;r<eligible.length;r++)for(let t=0;t<r;t++){
    const i=eligible[r],j=eligible[t],d=distance(H[i],H[j],limit);
    if(d>limit)continue;
    if(d===0){coincident[i].push(j);coincident[j].push(i);zero++;continue;}
    near[i].push(j);near[j].push(i);edges++;
  }
  if(zero!==0)throw Error("new coincident rows require explicit duplicate handling");
  return {H,ids,indices,near,pass,shift,R2,limit,radius,start,alt,truth,tail,
    geometry:{n:H.length,eligible:eligible.length,pairs:eligible.length*(eligible.length-1)/2,edges,zero}};
}

function batch(p,member,minimum,lower,radial){
  const {H,ids,indices,near,pass,shift,R2,radius,start,truth,tail}=p;
  const valid=indices.map(i=>member(i)&&pass[i]&&(!radial||shift[i]<=radius));
  const counts={},events=[];
  let accepted=0,correct=0,refused=0,wrong=0,negative=0,negativeActions=0;
  for(let i of indices){
    if(!member(i)) continue;
    const panel=counts[ids[i]]??={n:0,pass:0,actions:0};
    panel.n++;
    if(valid[i])panel.pass++;
    let pred={id:-1};
    const n=valid[i]?near[i].filter(j=>valid[j]&&(!lower||distance(H[i],H[j])>R2/25)):[];
    if(1+n.length>=minimum)pred=start(H[i],mean(H,[i,...n]));
    if(pred.id>=0){accepted++;panel.actions++;}
    if(i<48){
      if(pred.id<0)refused++;
      else if(pred.id===truth[i]&&tail[i])correct++;
      else wrong++;
    }else{
      negative++;
      if(pred.id>=0){
        negativeActions++;
        events.push({row:i,source:ids[i],poolIndex:i>=898?i-898:null,
          peers:n,id:pred.id,gap:pred.gap,shift:shift[i]});
      }
    }
  }
  return {minimum,lower,radial,accepted,correct,refused,wrong,negative,negativeActions,counts,events};
}
function stream(p,wide,rounds=64,coherence=false){
  const {H,ids,indices,near,pass,shift,R2,limit,radius,start,alt,truth,tail}=p;
  // A is not in either stream. Filtering earlier IDs is the only use of the
  // static graph. Group means and decisions never use future members.
  const base=indices.filter(i=>i>=16&&(wide||i<112));
  let state=0x03261224;
  function rand(){state^=state<<13;state^=state>>>17;state^=state<<5;return state>>>0;}
  const permutations=count(rounds,()=>{
    const q=base.slice();
    for(let j=q.length-1;j>0;j--){
      const k=rand()%(j+1);[q[k],q[j]]=[q[j],q[k]];
    }
    return q;
  });
  const computed=new Map();
  function centroid(history){
    const key=history.join(",");
    if(!computed.has(key))computed.set(key,{h:mean(H,history),contacts:new Map(),classify:new Map()});
    return computed.get(key);
  }
  function test(minimum,radial,dual=false,rule=null){
    const trials=[0,1].map(()=>({correct:0,refused:0,wrong:0,guard:0,old:0,additional:0,
      negativeActionBySource:{},multiMatch:0}));
    let maxClusters=0,maxReady=0;
    for(const order of permutations){
      const singles=new Set(),groups=[];
      function predict(i,r){
        if(!pass[i]||(radial&&shift[i]>radius))return -1;
        const alone=near[i].filter(x=>singles.has(x));
        if(singles.has(i))alone.push(i);
        let hit=null;
        for(const g of groups){
          const m=g.center;
          if(!m.contacts.has(i))m.contacts.set(i,distance(H[i],m.h,limit)<=limit);
          if(m.contacts.get(i)){
            if(hit){r.multiMatch++;return -1;}
            hit=g;
          }
        }
        if(alone.length+Number(!!hit)>1){r.multiMatch++;return -1;}
        if(!hit&&!alone.length){singles.add(i);return -1;}
        if(!hit){
          const j=alone[0];
          if(distance(H[i],H[j])<=R2/25)return -1;
          singles.delete(j);
          hit={history:[j,i],center:centroid([j,i])};groups.push(hit);
        }else if(hit.history.length<minimum&&
          hit.history.every(j=>distance(H[i],H[j])>R2/25)){
          hit.history.push(i);hit.center=centroid(hit.history);
        }
        const two=dual&&hit.history.length===2;
        if(hit.history.length<minimum&&!two)return -1;
        const m=hit.center;
        if(!m.classify.has(i)){
          const score=start(H[i],m.h);
          m.classify.set(i,{y:score.id,score});
        }
        const a=m.classify.get(i);
        if(two){
          if(a.alt===undefined)a.alt=alt(H[i],m.h);
          if(a.y!==a.alt.id)return -1;
          if(rule&&(!a.score[rule]||!a.alt[rule]))return -1;
        }
        return a.y;
      }
      for(const r of trials)for(const i of order){
        const y=predict(i,r);
        if(i<48){
          if(y<0)r.refused++;
          else if(y===truth[i]&&tail[i])r.correct++;
          else r.wrong++;
        }else if(y>=0){
          if(i<72)r.guard++;
          else if(i<112)r.old++;
          else r.additional++;
          r.negativeActionBySource[ids[i]]=(r.negativeActionBySource[ids[i]]||0)+1;
        }
      }
      maxClusters=Math.max(maxClusters,singles.size+groups.length);
      maxReady=Math.max(maxReady,groups.filter(x=>x.history.length===minimum).length);
    }
    return {minimum,radial,dual,...(rule?{rule}:{}),trials,maxClusters,maxReady};
  }
  return {wide,seed:"0x03261224",rounds,perRound:base.length,targets:32,guard:24,old:40,
    additional:base.length-96,profiles:coherence?[test(3,true),test(3,true,true),test(3,true,true,"majority"),test(3,true,true,"strict")]:[test(3,false),test(4,false),test(3,true),test(3,false,true),test(3,true,true)]};
}
function run(data){
  const p=prepare(data),full=()=>true;
  const batches=[batch(p,full,3,false,false),batch(p,full,3,true,false),
    batch(p,full,4,false,false),batch(p,full,4,true,false),batch(p,full,3,false,true)];
  const separate={};
  for(const k of [...new Set(p.ids)].slice(5)){
    const b=batch(p,i=>p.ids[i]===k,3,false,false);
    separate[k]=[b.negative,b.negativeActions];
  }
  return {source:"8f67964b87d35f58ab2471caf88c5aebac16d7e7",geometry:p.geometry,
    maxFirstDistance:Math.sqrt(p.R2),gateRMS:p.radius,
    firstMaxShift:Math.max(...p.shift.slice(0,48)),
    falseMinShift:Math.min(...batches[0].events.map(x=>x.shift)),
    batches,separate,streams:[stream(p,false),stream(p,true)]};
}
module.exports={run,open,prepare,stream,distance};
if(require.main===module){
  const data=require("./read.cjs").load(process.argv[2]);
  console.log(JSON.stringify(run(data),null,2));
}
