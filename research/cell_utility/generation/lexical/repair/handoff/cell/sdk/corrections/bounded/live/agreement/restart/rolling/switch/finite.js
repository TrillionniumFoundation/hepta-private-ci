function selectors(codes) {
  const solve = (edgeLists) => {
    // One unit per left entry, one unit capacity per distinct byte string.
    const n=edgeLists.length;
    const costs=new Map();
    for(const e of edgeLists.flat()) costs.set(e.code,e.len);
    const symbols=[...costs.keys()], id=new Map(symbols.map((s,i)=>[s,i]));
    const price=symbols.map(s=>costs.get(s));
    const lists=edgeLists.map(items=>[...new Set(items.map(e=>id.get(e.code)))]);
    const m=price.length, selected=Array(n).fill(-1), owner=Array(m).fill(-1);
    // Sort candidate output strings from shortest to longest. Accept iff a matching exists.
    // A rearrangement may be needed even though a cheap string never has to be lost.
    const allowed=Array.from({length:m},()=>[]);
    lists.forEach((vs,u)=>vs.forEach(v=>allowed[v].push(u)));
    const labels=Array.from({length:m},(_,i)=>i).sort((a,b)=>price[a]-price[b]||a-b);
    const seen=new Int32Array(m);
    let pass=0;
    function add(v) {
      if (seen[v]===pass) return false;
      seen[v]=pass;
      for(const u of allowed[v]) {
        if(selected[u]<0 || add(selected[u])) {
          selected[u]=v;owner[v]=u;
          return true;
        }
      }
      return false;
    }
    const counts={};
    for(const v of labels){
      pass++;
      if(add(v)) counts[price[v]]=(counts[price[v]]||0)+1;
    }
    if(selected.some(v=>v<0)) throw Error("matching impossible");
    if(selected.some((v,u)=>owner[v]!==u || !lists[u].includes(v))) throw Error("matching");
    let bound=0;
    const certificate=[];
    for(let b=0;b<Math.max(...price);b++) {
      // Compute a minimum vertex cover in the restriction to outputs of length <= b.
      const left=selected.map(v=>price[v]>b), right=Array(m).fill(false);
      const queue=left.map((x,u)=>x?u:-1).filter(u=>u>=0);
      for(let k=0;k<queue.length;k++){
        for(const v of lists[queue[k]]) if(price[v]<=b && !right[v]) {
          right[v]=true;
          const j=owner[v];
          if(j<0) throw Error("not maximal");
          if(!left[j]){left[j]=true;queue.push(j);}
        }
      }
      let lhs=left.filter(x=>!x).length,rhs=right.filter(Boolean).length;
      lists.forEach((vs,u)=>vs.forEach(v=>{if(price[v]<=b && left[u]&&!right[v]) throw Error("uncovered");}));
      if(lhs+rhs!==selected.filter(v=>price[v]<=b).length) throw Error("untight");
      certificate.push([b,lhs,rhs]);
      bound+=n-lhs-rhs;
    }
    const best=selected.reduce((acc,v)=>acc+price[v],0);
    if(best!==bound) throw Error("certificate");
    const noConflict=edgeLists.reduce((a,row)=>a+Math.min(...row.map(j=>j.len)),0);
    return {best,noConflict,counts,certificate};
  };
  const results={};
  for(const subset of ["L","B","M","LB","LM","MB","LBM","R","RL","RB","RM","RLB","RLM","RMB","RLBM"]) {
    const lists=codes.L.map((v,i)=>[...subset].map(name=>codes[name][i]));
    results[subset]=solve(lists);
  }
  return results;
}
// Run with node or any modern JS engine with BigInt. No dependencies.
function experiment() {
  const Q = 1n << 24n, D = 8n*Q, W = 4;
  function check(v) { if (!v) throw Error("consistency failure"); }
  const words = [""];
  for (let i=0; i<W; i++) for (const w of words.slice()) if (w.length===i) words.push(w+"1", w+"2");
  const traces = words.flatMap(a=>words.map(b=>a+"0"+b+"0"));
  check(words.length===31 && new Set(traces).size===961);
  function cell(depth,prev) { return depth ? prev + (depth>1 ? 2 : 0) : 0; }
  function learn(data) {
    const totals = Array.from({length:5},()=>[1n,1n]);
    for (const w of data) {
      let n=0,p=0;
      for (const ch of w+"0") {
        const y=Number(ch);
        totals[cell(n,p)][+(y!==0)]++;
        n++; p=y;
      }
    }
    return totals.map(([a,b])=>(b*Q+(a+b)/2n)/(a+b));
  }
  const g=["","1","","1","","1","","1"], c=Array(8).fill("121"), x=["2"];
  const models={L:learn([...g,...x]), B:learn([...g,...c,...x]), M:learn([...g,...g,...x])};
  function bounds(q) { return [0n,D-8n*q,D-q,D]; }
  const full = D**BigInt((W+1)*2);
  function encode(w,model) {
    let a=0n,b=1n,d=1n,depth=0,p=0,errors=0,loss=0n,choices="";
    for (const ch of w) {
      const y=Number(ch),target=+(y>0),q=model[cell(depth,p)],e=bounds(q);
      const r=b-a;
      [a,b,d]=[a*D+r*e[y],a*D+r*e[y+1],d*D];
      const choice=+(2n*q>Q);
      errors+=+(choice!==target);
      loss+=(q-Q*BigInt(target))**2n;
      choices+=String(choice);
      p=y; depth=y ? depth+1 : 0;
    }
    // Enumerate byte lengths rather than the production binary search.
    let scale=1n;
    for(let len=0;len<=34;len++,scale*=256n) {
      const n=(a*scale+d-1n)/d;
      if(n*d<b*scale) return {code:len+"."+n,n,scale,len,errors,loss,choices,mass:(b-a)*(full/d)};
    }
    throw Error("no code point");
  }
  // Independent point walk on the full interval, without residual renormalization.
  function decode(point,model) {
    let lo=0n,hi=full,depth=0,p=0,windows=0,s="";
    const z=point.n*(full/point.scale);
    check(full%point.scale===0n);
    while(windows<2) {
      const width=hi-lo;
      check(width%D===0n);
      const edges=bounds(model[cell(depth,p)]).map(t=>lo+t*(width/D));
      const y=edges.findIndex(t=>t>z)-1;
      check(0<=y && y<=2);
      s+=String(y); lo=edges[y]; hi=edges[y+1]; p=y;
      if(y) {depth++;check(depth<=W);} else {depth=0;windows++;}
    }
    return s;
  }
  const codes={},inverses={};
  for(const [name,q] of Object.entries(models)) {
    codes[name]=traces.map(s=>encode(s,q));
    inverses[name]=new Map(codes[name].map((item,i)=>[item.code,i]));
    check(inverses[name].size===traces.length);
    codes[name].forEach((e,i)=>check(decode(e,q)===traces[i]));
  }
  // Receipt decorations are not model selectors.
  function lane(name,i,tag) {
    const data=codes[name][i], decoded=decode(data,models[name]);
    return {receipt:tag,decoded,code:data.code,errors:data.errors};
  }
  let receiptOnly=0;
  traces.forEach((s,i)=>{
    for(const name of ["L","B"]) {
      const a=lane(name,i,0),b=lane(name,i,1);
      check(a.receipt!==b.receipt && a.code===b.code && a.decoded===b.decoded && a.decoded===s && a.errors===b.errors);
      receiptOnly++;
    }
  });
  const cross={};
  for(const [n,m] of [["L","B"],["L","M"],["M","B"]]) {
    const count = {equalBytes:0,secondShorter:0,secondLonger:0,samePayload:0,
      ambiguous:0,differentChoices:0,secondFewerErrors:0,secondMoreErrors:0,secondSameErrors:0};
    for(let i=0;i<traces.length;i++) {
      const a=codes[n][i],b=codes[m][i];
      count[b.len===a.len?"equalBytes":b.len<a.len?"secondShorter":"secondLonger"]++;
      count[b.errors===a.errors?"secondSameErrors":b.errors<a.errors?"secondFewerErrors":"secondMoreErrors"]++;
      count.differentChoices+=+(a.choices!==b.choices);
      count.samePayload+=+(a.code===b.code);
      const j=inverses[m].get(a.code);
      if(j!==undefined && j!==i) count.ambiguous++;
    }
    cross[n+m]=count;
  }
  const pointSets=new Map();
  for(const items of Object.values(inverses)) for(const [k,v] of items) {
    if(!pointSets.has(k))pointSets.set(k,new Set());
    pointSets.get(k).add(v);
  }
  let ambiguous=[0,0,0,0];
  for(const items of pointSets.values())ambiguous[items.size]++;
  const required=ambiguous.findLastIndex(v=>v>0);
  function gcd(a,b) { a=a<0n?-a:a;while(b) [a,b]=[b,a%b];return a; }
  function ratio(n,d) { const g=gcd(n,d); return String(n/g)+"/"+String(d/g); }
  function expectation(weights) {
    const sum=f=>weights.reduce((v,p,i)=>v+p*BigInt(f(i)),0n);
    const total=sum(i=>1), len=sum(i=>traces[i].length), accum={};
    const descending=weights.slice().sort((a,b)=>a>b?-1:a<b?1:0);
    const optimum=descending.reduce((v,p,i)=>v+p*BigInt(i===0?0:i<=256?1:2),0n);
    const metric=(num,den)=>({exact:ratio(num,den),value:Number(num)/Number(den)});
    const raw=sum(i=>Math.ceil(traces[i].length/4));
    for(const [name,items] of Object.entries(codes)) {
      const bytes=sum(i=>items[i].len);
      check(bytes>=optimum);
      accum[name]={bytes:metric(bytes,total),errors:metric(sum(i=>items[i].errors),len),
        brier:metric(sum(i=>items[i].loss),len*Q*Q),savedVsRaw:metric(raw-bytes,total)};
    }
    return {symbolCount:metric(len,total),raw:metric(raw,total),optimum:metric(optimum,total),models:accum};
  }
  const distributions={uniform:expectation(traces.map(()=>1n))};
  for(const name of ["L","B","M"]) distributions[name]=expectation(codes[name].map(item=>item.mass));
  // The sorted code length theorem checked for every permutation on a small nonuniform source.
  let permutations=0,min=null;
  function permute(prefix,rest) {
    if(!rest.length){
      const price=prefix.reduce((v,p,i)=>v+p*[0,1,1,2,2,2,2][i],0);
      min=min===null?price:Math.min(min,price);permutations++;
    } else rest.forEach((item,i)=>permute(prefix.concat(item),rest.filter((_,j)=>i!==j)));
  }
  permute([],[7,2,13,11,3,17,5]);
  check(permutations===5040 && min===13+11+2*(7+5+3+2));
  codes.R = traces.map(s=>{
    let n=0n;
    for(const t of s) n=n*4n+BigInt(t);
    const len=Math.ceil(s.length/4);
    n<<=BigInt(8*len-2*s.length);
    return {len,code:len+"."+n};
  });
  if(new Set(codes.R.map(e=>e.code)).size!==traces.length)throw Error("raw");
  return {select:selectors(codes),depth:W,wordCount:words.length,trialCount:traces.length,receiptOnly,ambiguous,
    maxDecodes:required,cross,distributions,small:{permutations,min}};
}
const result=experiment();
const expectedTotals = {L:2710, B:2814, M:2809, R:2417, LBM:2538, RLBM:2279};
for(const [name,n] of Object.entries(expectedTotals)) {
  if(result.select[name].best!==n) throw Error("changed total");
}
if (result.receiptOnly!==1922 || result.ambiguous.join()!=="0,2725,62,7")
  throw Error("inconsistent counterfactuals");
console.log(JSON.stringify(result,null,2));
