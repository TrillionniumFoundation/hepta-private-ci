"use strict";

// Independent of the parity solver. Compare a candidate to the continuous
// assignment relaxation by minimizing a one-dimensional rational dual.
const {check,integer,exact,zero,one,two,add,sub,mul,div,scale,sum,lt,min,max,T,slope,nonnegative,bracket,menu} =
  require("../evaluation/price_support.cjs");

function evaluate(record,archive,scope) {
  const cost=menu("heads",scope),counts=record.counts,n=counts.reduce((a,b)=>a+b,0);
  check(counts.length===4 && counts.every(x=>integer(x)>0n) && n%2===0,"counts");
  check([n,3*n/2,2*n].includes(record.budget),"capacity");
  check(record.tickets.length===record.histograms.length &&
        record.tickets.reduce((a,x)=>a+integer(x),0n)===4294967296n,"ticket mass");
  const mass=counts.map(()=>cost.map(()=>0n));
  const spending=[];
  for (const [k,table] of record.histograms.entries()) {
    const ticket=integer(record.tickets[k]);
    check(ticket>0n && table.length===4,"histogram");
    let paid=0;
    for (const [b,row] of table.entries()) {
      check(row.length===83 && row.reduce((a,x)=>a+integer(x),0n)===BigInt(counts[b]),"totals");
      for (const [j,x] of row.entries()) if (x>0) {
        check(cost[j]!==null,"out-of-menu assignment");
        paid+=cost[j]*x;
        mass[b][j]+=ticket*BigInt(x);
      }
    }
    check(paid<=record.budget,"hard cap");
    spending.push(paid);
  }
  const rows=[];
  let value=zero;
  for (let b=0;b<4;b++) {
    const raw=archive.signals[b].map(exact),Z=sum(raw);
    check(raw.length===4 && raw.every(nonnegative) && lt(zero,Z),"law");
    const p=raw.map(x=>div(x,Z));
    const u=archive.table[b].map(r=>r.map(exact));
    check(u.length===4 && u.every(r=>r.length===83 && r.every(x=>
      nonnegative(add(one,scale(x,10))) && nonnegative(sub(one,scale(x,4))))),"u");
    const pi=mass[b].map(x=>[x,4294967296n*BigInt(counts[b])]);
    const q=u.map(r=>sum(r.map((x,j)=>mass[b][j]?mul(pi[j],x):zero)));
    const h=sum(q.map((x,z)=>mul(p[z],T(x))));
    value=add(value,scale(T(h),counts[b]));
    const w=p.map((a,z)=>mul(mul(a,slope(h)),slope(q[z])));
    rows.push({u,w,pi,p,at:sum(q.map((x,z)=>mul(x,w[z])))});
  }
  return {n,counts,rows,cap:record.budget,value:div(value,[BigInt(n),1n]),spending};
}

function transport(row) {
  // Invert the declared one-eighth smoothing on each static action.
  // This constructs an extension of the rounded price book, not hidden raw data.
  const {p,u,w}=row;
  const alpha=p.map(a=>div(one,scale(a,36)));
  check(alpha.every(a=>lt(a,one)),"unidentified empty cell");
  const unscaled=p.map((v,z)=>div(sub(scale(v,36),one),[32n,1n]));
  const pooled=sum(w.map((s,z)=>mul(s,alpha[z])));
  const weights=w.map((s,z)=>add(mul(s,sub(one,alpha[z])),mul(pooled,unscaled[z])));
  const rows=u.map(r=>r.slice());
  for (const start of [11,47]) for (let j=start;j<=start+35;j+=7) {
    const mean=sum(p.map((a,z)=>mul(a,u[z][j])));
    for (let z=0;z<4;z++) {
      const value=div(sub(u[z][j],mul(alpha[z],mean)),sub(one,alpha[z]));
      check(nonnegative(add(one,scale(value,10))) && nonnegative(sub(one,scale(value,4))),"recovered reward");
      rows[z][j]=value;
    }
  }
  return {weights,rows};
}

function prices(row,mode) {
  const cost=menu("heads",mode==="S"?"static":"full");
  const proposals=[[],[],[]];
  const gain=values=>sum(values.map((x,z)=>mul(row.w[z],x)));
  for (let j=0;j<cost.length;j++) if (cost[j]!==null) {
    proposals[cost[j]].push({j,w:gain(row.u.map(r=>r[j]))});
  }
  // This is an upper bound. It uses the joint change z even after buying
  // just one modality. The continuation index may differ across all four z.
  if (mode==="oracle" || mode==="restored") {
    const {weights,rows}=mode==="restored"?transport(row):{weights:row.w,rows:row.u};
    for (const start of [11,47]) {
      const order=[start,start+7,start+14,start+21,start+28,start+35];
      const choice=rows.map(r=>order.reduce((i,j)=>lt(r[i],r[j])?j:i));
      proposals[2].push({j:choice,w:sum(rows.map((r,z)=>mul(weights[z],r[choice[z]])))});
    }
  }
  return proposals.map(a=>{
    const best=a.reduce((i,j)=>lt(i.w,j.w)?j:i);
    const other=a.filter(x=>x!==best).map(x=>x.w);
    return {...best,second:other.length?other.reduce(max):null};
  });
}

function envelope(point,mode) {
  const best=point.rows.map(row=>prices(row,mode));
  const pivots=[zero];
  for (const r of best) for (let i=0;i<3;i++) for (let j=i+1;j<3;j++) {
    const slope=div(sub(r[j].w,r[i].w),[BigInt(j-i),1n]);
    if (nonnegative(slope)) pivots.push(slope);
  }
  let answer;
  for (const price of pivots) {
    let gain=scale(price,point.cap);
    const choices=[];
    for (const [b,r] of best.entries()) {
      const adjusted=r.map(({w},j)=>sub(w,scale(price,j)));
      const support=adjusted.reduce(max);
      choices.push(adjusted.flatMap((v,k)=>lt(v,support)?[]:[{cost:k,rule:r[k].j}]));
      gain=add(gain,scale(sub(support,point.rows[b].at),point.counts[b]));
    }
    if (!answer || lt(gain,answer.gain)) answer={price,gain,choices};
  }
  const gap=div(answer.gain,[BigInt(point.n),1n]);
  const result={price:bracket(answer.price),gap:bracket(gap),choices:answer.choices,
                upper:bracket(add(point.value,gap)),equals:gap[0]===0n};
  return result;
}

function audit(record,archive,mode) {
  const point=evaluate(record,archive,mode==="S"?"static":"full");
  const bound=envelope(point,mode);
  const value=bracket(point.value);
  check(value[0]===String(record.limits[0]) && BigInt(value[1])<=integer(record.limits[1]),"value");
  check(BigInt(bound.gap[0])>=0n,"negative gap");
  return {value,spending:point.spending,...bound};
}

function interval(point,mode) {
  const roots=point.rows.map(row=>prices(row,mode));
  let lower=zero,upper=null,advantage=null;
  for (const [b,[skip,single,pair]] of roots.entries()) {
    check(single.j===4 && point.rows[b].pi[4][0]===point.rows[b].pi[4][1],"voice only");
    const lo=sub(pair.w,single.w),hi=sub(single.w,skip.w);
    lower=max(lower,lo);
    upper=upper===null?hi:min(upper,hi);
    const extra=sub(single.w,single.second);
    advantage=advantage===null?extra:min(extra,advantage);
  }
  check(lt(lower,upper)&&lt(zero,advantage),"no strict common price interval");
  const slack=min(advantage,div(sub(upper,lower),two));
  return {lower:bracket(lower),upper:bracket(upper),
          one_unit_margin:bracket(advantage),margin:bracket(slack),
          best_pairs:roots.map(r=>r[2].j)};
}

function first(book,plan) {
  const out={};
  for (const slot of ["17HP","71HP","131HP"]) for (const unit of ["event","rule"]) {
    const mode=unit==="event"?"oracle":"restored";
    const p=plan.plans[slot][unit].static;
    const a=book.fitted[slot][unit];
    const x=evaluate(p,a,"static");
    const proof=audit(p,a,mode);
    check(proof.equals && proof.spending.every(t=>t===x.n),"original price");
    out[slot+"/"+unit]={value:proof.value,...interval(x,mode),
      expanded_upper_delta:envelope({...x,cap:2*x.n},mode).gap};
  }
  return out;
}

if (typeof module!=="undefined") {
  module.exports={evaluate,envelope,audit,first};
  if (require.main===module) {
    const read=name=>JSON.parse(require("node:fs").readFileSync(
      __dirname+"/../evaluation/"+name+"_v1.json","utf8"));
    console.log(JSON.stringify(first(read("tables"),read("policies")),null,2));
  }
}
