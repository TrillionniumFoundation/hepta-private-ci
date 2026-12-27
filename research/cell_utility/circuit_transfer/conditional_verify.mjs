import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";

function verify(raw,labels,proof,manifest,hash) {
  function insist(test) {if (!test) throw Error("inconsistent decision or certificate");}
  insist(raw.length===221 && labels.length===8640);
  const tally=new Uint16Array(221*40*3);
  const edge=[0,232,452,665,864];
  for(let t=0;t<8640;t++){
    const answer=labels[t];
    insist(Number.isInteger(answer)&&answer>=0&&answer<60);
    const p=edge.findIndex(v=>10*v>t)-1, base=raw[0][t+472];
    for(let i=0;i<221;i++){
      const x=raw[i][t+472],start=3*(40*i+10*p+t%10);
      if(x===base)continue;
      tally[start]++;
      if(x===answer)tally[start+1]++;
      if(base===answer)tally[start+2]++;
    }
  }
  const out=new Uint8Array(tally.length*2);
  const view=new DataView(out.buffer);
  tally.forEach((v,j)=>view.setUint16(2*j,v,true));
  insist(hash(out)===manifest.tables.sha256 && proof.source===manifest.tables.sha256);
  function parse(entries){
    const s=new Map();
    let denom=1n;
    for(const [key,str] of entries) {
      const [n,d]=str.split('/').map(x=>BigInt(x));
      insist(n>0n && (d??1n)>0n && !s.has(key));
      s.set(key,[n,d??1n]);
      denom*=d??1n;
    }
    return [new Map([...s].map(([k,[n,d]])=>[k,n*(denom/d)])),denom];
  }
  const count=(row,q,b)=>BigInt(tally[3*(40*row+10*Math.floor(q/6)+4+q%6)+b]);
  const delta=(row,q)=>count(row,q,1)-count(row,q,2);
  let checks=0,total=0;
  for(const fee of [1,2,4])for(const hold of ["all","0","1","2","3"])for(const [i,pair] of [3,5,6].entries()){
    const {prob,dual,value}=proof.solutions[fee][hold][pair];
    const coords=Array.from({length:24},(_,k)=>k).filter(q=>String(Math.floor(q/6))!==hold);
    const [x,a]=parse(prob),[y,b]=parse(dual);
    const row=j=>8+71*i+j;
    insist([...x.keys()].every(j=>Number.isInteger(j)&&j>=0&&j<=70));
    insist([...y.keys()].every(j=>j===-1||(Number.isInteger(j)&&j>=0&&j<48&&coords.includes(j%24))));
    insist([...x.values()].reduce((u,v)=>u+v,0n)===a);
    let cost=y.get(-1)??0n;
    let primal=0n;
    for(const q of coords){
      let net=0n;
      for(const [j,m] of x){
        net+=m*delta(row(j),q);
        primal+=m*(count(row(j),q,1)-BigInt(fee)*count(row(j),q,2));
      }
      insist(net>=0n && net<=delta(7,q)*a);
      cost+=(y.get(q)??0n)*delta(7,q);
    }
    for(let j=0;j<=70;j++){
      let charge=y.get(-1)??0n,price=0n;
      for(const q of coords){
        charge+=((y.get(q)??0n)-(y.get(q+24)??0n))*delta(row(j),q);
        price+=count(row(j),q,1)-BigInt(fee)*count(row(j),q,2);
      }
      insist(charge>=price*b);
      total++;
    }
    const [num,den]=value.split('/').map(q=>BigInt(q));
    insist(primal*b===cost*a && num*a===primal*(den??1n));
    checks++;
  }
  insist(total===3195 && checks===45);
  return {tables:hash(out),actions:221*9112,programs:checks,inequalities:total};
}
const read=name=>JSON.parse(readFileSync(new URL(name,import.meta.url),"utf8"));
const ledger=read("./conditional_lock.json");
const hash=buf=>createHash("sha256").update(buf).digest("hex");
const buf=readFileSync(process.argv[2]);
if(hash(buf)!==ledger.sha256 || buf.length!==221*9112)throw Error("wrong candidate file");
const raw=Array.from({length:221},(_,i)=>buf.subarray(9112*i,9112*i+9112));
const labels=JSON.parse(readFileSync(0,"utf8"));
console.log(JSON.stringify(verify(raw,labels,read("./conditional_mix.json"),read("./conditional_eval.json"),hash)));
