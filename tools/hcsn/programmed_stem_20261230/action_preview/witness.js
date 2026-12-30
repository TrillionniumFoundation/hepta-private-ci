"use strict";
// One row. A display and a durable file contain two bits A,B.
// A is always described as purchase. In the second possible world, it is actually transfer.
function ambiguity(receipts) {
  const demand=(x,msg)=>{if(!x)throw Error(msg)};
  const commands=["clearA","writeA","clearB","writeB","undo","save","reopen","read"];
  // Bounds: two-bit working row, two-bit saved row and optional two-bit one-level undo.
  const initial=[0,0,-1];
  function transition(s,op) {
    let [current,saved,undo]=s;
    if(op<4) {
      const channel=op>>1,mask=1<<channel;
      undo=current;
      current=(op&1)?current|mask:current&~mask;
    } else if(op===4&&undo!==-1){
      current=undo;undo=-1;
    } else if(op===5)saved=current;
    else if(op===6){current=saved;undo=-1}
    return [current,saved,undo];
  }
  function world(hidden) {
    return {
      see(s) {
        const row=x=>[x&1,x>>1,1+(x&1),x&1,x>>1];
        return [row(s[0]),row(s[1]),s[2]!==-1];
      },
      next(s,op){return transition(s,op)},
      success(s){return s[1]===(1<<hidden)},
      independent(){return hidden}
    };
  }
  const L=world(0),R=world(1);
  const seen=new Set(),todo=[[initial,initial,[]]];
  let links=0,divergent=0,first=null;
  while(todo.length){
    const [a,b,prefix]=todo.shift();
    const key=JSON.stringify([a,b]);
    if(seen.has(key))continue;
    seen.add(key);
    demand(JSON.stringify(L.see(a))===JSON.stringify(R.see(b)),"distinguishable");
    if(L.success(a)!==R.success(b)){
      divergent++;
      if(first===null)first={prefix,visible:L.see(a),left:L.success(a),right:R.success(b)};
    }
    for(let k=0;k<commands.length;k++){
      todo.push([L.next(a,k),R.next(b,k),[...prefix,commands[k]]]);
      links++;
    }
  }
  demand(first.prefix.length===2 && divergent>0,"missing minimal example");
  demand(L.independent()!==R.independent(),"contract");
  const choices=[0,1,2,3];
  for(const s of choices)demand(!(L.success([s,s,-1])&&R.success([s,s,-1])),"common solution");
  function gcd(a,b){while(b){let c=a%b;a=b;b=c}return a}
  function cut(good,bad,pause) {
    demand(good>pause&&bad<pause,"threshold assumptions");
    let n=pause-bad,d=good-bad,c=gcd(n,d);
    return [n/c,d/c];
  }
  // p in {0,...,100}/100 means that the external bit is correct independently of the world.
  const sweep=[];
  for(let p=0;p<=100;p++){
    let yes=0,no=0,skip=0;
    for(let actual=0;actual<=1;actual++){
      for(let j=0;j<100;j++){
        const signal=j<p?actual:1-actual;
        if(signal!==0)skip++;
        else if(actual===0)yes++;
        else no++;
      }
    }
    demand(yes===p&&no===100-p&&skip===100,"grid");
    if([0,50,80,81,88,89,100].includes(p))sweep.push({p,yes,no,skip,utility:yes-4*no,visible:yes-8*no});
  }
  const t=receipts.total;
  function fixed(k){return cut(t.registered[k],t.opposite[k],t.missing[k])}
  return {kind:"mathematical_counterexample_only",visible_state_pairs:seen.size,common_edges:links,
      different_business_outcomes:divergent,shortest:first,worst_case_observation_bits:1,
      balanced_threshold:{base:cut(1,-4,0),visible:cut(1,-8,0)},
      fixture_mixture_threshold:{base:fixed("value"),visible:fixed("net_visible")},balanced_trials_per_grid_point:200,sweep};
}
if(typeof module!=="undefined" && typeof require==="function" && require.main===module) {
  const fs=require("fs"),p=require("path");
  const reference=JSON.parse(fs.readFileSync(p.join(__dirname,"REFERENCE.json"),"utf8"));
  console.log(JSON.stringify(ambiguity(reference)));
}
