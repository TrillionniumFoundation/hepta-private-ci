"use strict";

// Standalone exact-arithmetic certificate, independent of the Python optimizers.
// Run with node price_support.cjs in the evaluation folder.

function check(value, msg) {
  if (!value) throw new Error(msg);
}

function integer(x) {
  check(Number.isSafeInteger(x) && x >= 0, "nonnegative integer");
  return BigInt(x);
}

function simplify(n,d) {
  check(d > 0n,"denominator");
  let a = n < 0n ? -n : n;
  let b = d;
  while (b !== 0n) [a,b] = [b,a%b];
  return [n/a,d/a];
}

function exact(x) {
  check(Number.isFinite(x),"finite price table");
  const b = new DataView(new ArrayBuffer(8));
  b.setFloat64(0,x,false);
  const top = b.getUint32(0,false);
  const exponent = (top >>> 20) & 2047;
  const fraction = (BigInt(top & 1048575)<<32n) | BigInt(b.getUint32(4,false));
  const mantissa = (top >>> 31 ? -1n : 1n)*(fraction + (exponent ? (1n<<52n) : 0n));
  const shift = (exponent || 1)-1075;
  if (shift>0) return [mantissa<<BigInt(shift),1n];
  return simplify(mantissa,1n<<BigInt(-shift));
}

const zero=[0n,1n],one=[1n,1n],two=[2n,1n];
const add=([n,d],[x,y])=>simplify(n*y+d*x,d*y);
const sub=([n,d],[x,y])=>simplify(n*y-d*x,d*y);
const mul=([n,d],[x,y])=>simplify(n*x,d*y);
const div=([n,d],[x,y])=>simplify(n*y,d*x);
const scale=(a,n)=>mul(a,[BigInt(n),1n]);
const sum=a=>a.reduce(add,zero);
const lt=([n,d],[x,y])=>n*y<d*x;
const min=(a,b)=>lt(a,b)?a:b;
const max=(a,b)=>lt(a,b)?b:a;
const T=u=>mul(u,sub(one,u));
const slope=u=>sub(one,mul(two,u));
const nonnegative=u=>!lt(u,zero);

function floor([n,d]) {
  return n>=0n ? n/d : -((-n+d-1n)/d);
}

function bracket(a) {
  const q=scale(a,10n**16n);
  return [floor(q).toString(),(-floor(scale(q,-1))).toString()];
}

function menu(family,scope) {
  if (family==="market") return [0,1,2,2,2,1,2,2,2];
  const costs=[0,1,1,2,1,2,2,1,2,2,2];
  for (let i=0;i<72;i++) {
    const left=Math.floor((i%36)/6),right=i%6;
    const eligible = scope==="full" || (scope==="static" && left===right)
      || (scope==="observe" && left%5===0 && right%5===0);
    costs.push(eligible?1+Number(left+right>0):null);
  }
  if (scope==="observe") for (let j=1;j<11;j++) costs[j]=null;
  const sizes={full:83,static:23,edit:11,observe:9};
  check(costs.filter(x=>x!==null).length===sizes[scope],"scope");
  return costs;
}

function analyze(family,scope,archive,record,bounds,cohort) {
  const price=menu(family,scope);
  const n=cohort.reduce((a,b)=>a+b,0);
  check(cohort.length===4 && cohort.every((v,b)=>v>0 && record.counts[b]===v),"roots");
  check(record.tickets.length===1 && record.tickets[0]===2**32 &&
        record.histograms.length===1,"single integer plan");
  const m=record.histograms[0],cap=family==="market"?Math.floor(n/2):n;
  check(cap===record.budget,"budget");
  const G=[],positive=[],conditions=[];
  let used=0,value=zero;
  for (let b=0;b<4;b++) {
    const row=m[b];
    check(row.length===price.length && row.reduce((a,x)=>a+integer(x),0n)===integer(cohort[b]),"counts");
    const support=[];
    for (let j=0;j<row.length;j++) if (row[j]) {
      check(price[j]!==null,"not allowed");
      used+=row[j]*price[j];
      support.push(j);
    }
    positive.push(support);
    const p=archive.signals[b].map(exact), z=sum(p);
    check(p.length===4 && p.every(nonnegative) && lt(zero,z),"probabilities");
    const a=p.map(t=>div(t,z));
    const u=archive.table[b].map(x=>x.map(exact));
    check(u.length===4 && u.every(x=>x.length===price.length &&
      x.every(t=>nonnegative(add(one,scale(t,10))) && !lt(one,scale(t,4)))),"reward");
    const q=u.map(x=>div(sum(support.map(j=>scale(x[j],row[j]))),[BigInt(cohort[b]),1n]));
    const h=sum(q.map((v,i)=>mul(a[i],T(v))));
    value=add(value,scale(T(h),cohort[b]));
    G.push(price.map((c,j)=>c===null?null:mul(slope(h),
      sum(q.map((v,i)=>mul(a[i],mul(slope(v),u[i][j])))))));
  }
  check(used===cap,"slack budget needs zero price");
  value=div(value,[BigInt(n),1n]);
  const exactBracket=bracket(value);
  check(exactBracket.every((x,i)=>x===String(bounds[i])),"rational value mismatch");
  let low=zero,high=null;
  for (let b=0;b<4;b++) for (const i of positive[b]) {
    for (let j=0;j<price.length;j++) if (price[j]!==null && i!==j) {
      const diff=price[j]-price[i];
      const gap=sub(G[b][i],G[b][j]);
      if (diff>0) low=max(low,div(scale(gap,-1),[BigInt(diff),1n]));
      else if (diff<0) {
        const ceiling=div(gap,[BigInt(-diff),1n]);
        high=high===null?ceiling:min(high,ceiling);
      } else check(nonnegative(gap),"better action at same cost");
      conditions.push({b,i,j,diff,gap});
    }
  }
  check(high!==null && !lt(high,low),"no common linear support");
  const lambda=div(add(low,high),two);
  let slack=null,where=null;
  for (const item of conditions) {
    const gap=add(item.gap,scale(lambda,item.diff));
    check(nonnegative(gap),"negative adjusted margin");
    if (!m[item.b][item.j] && (slack===null || lt(gap,slack))) {
      slack=gap;
      where=[item.b,item.i,item.j];
    }
  }
  const mixed=positive.filter(r=>r.length>1);
  check(mixed.length<=1 && mixed.every(r=>r.length===2 && Math.abs(price[r[0]]-price[r[1]])===1),"mixed support");
  const stable=lt(zero,slack) && lt(zero,lambda);
  const safe=mixed.length?min(lambda,div(slack,[3n,1n])):slack;
  return {
    positive,used,value:exactBracket,comparisons:conditions.length,
    price_low:bracket(low),price_high:bracket(high),mid:bracket(lambda),
    inactive_margin:bracket(slack),nearest:where,unique:stable,
    // Sufficient upper threshold on uniform utility error when priors are fixed.
    utility_threshold:bracket(div(scale(safe,1000),[5588n,1n])),
    signal_l1_threshold:bracket(div(scale(safe,1000),[957n,1n])),
  };
}

function certify(tables,policies) {
  const receipt={};
  check(Object.keys(tables.fitted).length===15 && Object.keys(policies.plans).length===15,"coverage");
  for (const s of [17,71,131]) {
    for (const arm of ["HP","HS","FP","RP","HO"]) {
      const x=policies.plans[s+arm];
      check(x && x.market,"slot");
      if (arm==="HP") {
        for (const unit of ["rule","event"]) {
          check(Object.keys(x[unit]).sort().join(",")==="edit,full,observe,static","menus");
        }
      } else check(Object.keys(x).length===1,"extra");
    }
  }
  check(tables.protocol===policies.protocol,"protocol");
  for (const [name,plan] of Object.entries(policies.plans)) {
    const a=tables.fitted[name];
    check(JSON.stringify(Object.keys(a).sort())===JSON.stringify(Object.keys(plan).sort()),"tables");
    const p=plan.market;
    receipt[name+"/market"]=analyze("market","market",a.market,p.allocation,p.limits,policies.counts);
    for (const unit of ["rule","event"]) if (plan[unit]) {
      for (const [scope,x] of Object.entries(plan[unit])) {
        check(x.scope===scope,"scope label");
        receipt[name+"/"+unit+"/"+scope]=analyze("heads",scope,a[unit],x,x.limits,policies.counts);
      }
    }
  }
  check(Object.keys(receipt).length===39,"number of fitted problems");
  return receipt;
}

if (typeof module!=="undefined") {
  module.exports={certify,check,integer,exact,zero,one,two,add,sub,mul,div,scale,sum,lt,min,max,T,slope,nonnegative,bracket,menu};
  if (require.main===module) {
    const read=name=>JSON.parse(require("node:fs").readFileSync(__dirname+"/"+name,"utf8"));
    console.log(JSON.stringify(certify(read("tables_v1.json"),read("policies_v1.json"))));
  }
}
