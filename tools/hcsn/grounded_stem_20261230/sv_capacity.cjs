'use strict';
// Post-hoc diagnostic only. Never return slot assignments or examples.
const {run}=require('./sv_score.cjs');
const {strip}=require('./sv_strip.cjs');
const {plan,read,check}=require('./sv_form.cjs');
const pop=x=>{let n=0;while(x){x&=x-1;n++}return n};
function curve(masks,k=16){
  const full=(1<<k)-1,f=new Int32Array(full+1);
  for(const m of masks){
    check(Number.isInteger(m)&&m>=0&&m<=full,'domain');f[m]++;
  }
  for(let b=1;b<=full;b<<=1)
    for(let u=0;u<full;u+=2*b)for(let v=u;v<u+b;v++)f[v+b]+=f[v];
  const best=Array(k+1).fill(0);
  for(let s=1;s<=full;s++){
    const n=pop(s);
    best[n]=Math.max(best[n],masks.length-f[full^s]);
  }
  for(let i=1;i<=k;i++)check(best[i]>=best[i-1],'monotonicity');
  return best.slice(1);
}
function total(curves){
  let bag=[0];
  for(const c of curves){
    const m=c.indexOf(c.at(-1)),next=Array(bag.length+m).fill(0);
    for(let j=0;j<bag.length;j++)for(let i=0;i<=m;i++)
      next[i+j]=Math.max(next[i+j],c[i]+bag[j]);
    bag=next;
  }
  return bag;
}
function sanity(){
  let seed=179;
  const rand=()=>seed=(Math.imul(seed,1664525)+1013904223)>>>0;
  for(let t=0;t<128;t++){
    const k=1+(rand()>>>9)%8,L=1<<k;
    const masks=Array.from({length:(rand()>>>11)%31},()=>(rand()>>>12)%L);
    const brute=Array(k).fill(0);
    for(let s=1;s<L;s++){
      const i=pop(s)-1;
      brute[i]=Math.max(brute[i],masks.filter(m=>m&s).length);
    }
    const less=curve(masks,k);
    check(brute.every((z,i)=>z===less[i]),'enumeration');
    const cs=[less,curve(masks.slice(0,7),k),curve(masks.slice(7),k)];
    const q=total(cs);
    for(let cost=0;cost<q.length;cost++){
      let top=0;
      for(let x=0;x<k;x++)for(let y=0;y<k;y++)for(let z=0;z<k;z++)
        if(x+y+z<=cost)top=Math.max(top,cs[0][x]+cs[1][y]+cs[2][z]);
      check(top===q[cost],'allocation');
    }
  }
  check(total([[2,3,4],[1,5,6],[1,1,1]]).join() === '4,8,9,10,11','knapsack');
  return 128;
}
function main(train,raw,p,commitment){
  const primary=run(train,raw,p,commitment),checked=sanity();
  const q=strip(raw).q,ys=JSON.parse(raw).map(x=>Number(x.Answer));
  const cells=new Map(),groups={};
  const add=(name,key,m)=>{
    const by=groups[name]??=new Map();
    if(!by.has(key))by.set(key,Array(16).fill(0));
    const h=by.get(key);
    for(let i=0;i<16;i++)h[i]+=(m>>>i)&1;
  };
  for(const [j,[b,t]] of q.entries()){
    const x=plan(b,t);if(!x)continue;
    let mask=0;
    for(let k=0;k<16;k++)if(read(x,k)===ys[j])mask|=1<<k;
    const a=x.row*16+x.col;
    if(!cells.has(a))cells.set(a,[]);
    cells.get(a).push(mask);
    const [[u,v],[w,z]]=x.ops;
    const inputs=JSON.stringify([a,x.ops]);
    add('address',a,mask);
    // BigInt keeps comparisons exact even on cross products beyond 2^53.
    const A=BigInt(u)*BigInt(z),B=BigInt(w)*BigInt(v);
    add('order',2*a+Number(A>=B),mask);
    add('divisible',2*a+Number(A>0n&&B>0n&&(A%B===0n||B%A===0n)),mask);
    add('numeric',inputs,mask);
    add('question',JSON.stringify([a,t]),mask);
    add('surface',JSON.stringify([b,t]),mask);
  }
  const bound={};
  for(const [name,by] of Object.entries(groups)){
    bound[name]={addresses:by.size,hits:[...by.values()].reduce((s,h)=>s+Math.max(...h),0)};
  }
  const curves=[...cells.values()].map(m=>curve(m)),budget=total(curves);
  const uniform=Array.from({length:16},(_,i)=>curves.reduce((s,c)=>s+c[i],0));
  check(budget[0]===primary.table&&bound.address.hits===primary.table&&
    uniform[15]===primary.reachable&&budget.at(-1)===primary.reachable,'bind');
  check(bound.order.hits<=uniform[1]&&bound.divisible.hits<=uniform[1],'bit upper');
  const slots=uniform.indexOf(primary.reachable)+1;
  return {checked,prediction:primary.receipt.prediction,bound,uniform,budget,slots,
    bits:Math.ceil(Math.log2(slots)),extra:budget.length-1};
}
module.exports={main,curve,sanity,total};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(main(...process.argv.slice(2).map(p=>fs.readFileSync(p,'utf8'))))+'\n');
}
