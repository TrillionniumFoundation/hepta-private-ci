"use strict";
// Final query of a causal, two-head, one-dimensional dot-product attention layer.
// Nothing in attend() reads the oracle, a role-presence bit or a validity judgment.
const a=require("node:assert/strict"),fs=require("node:fs"),c=require("node:crypto");
const bind=require("./evidence_bind.cjs");
const mat=(m,x)=>m.map(w=>w.reduce((s,v,i)=>s+v*x[i],0));
const relu=v=>Math.max(0,v);
const E=[
  [1,0,0,0],[-1,0,0,0],[1,0,0,-.5],[-1,0,0,-.5],
  [0,1,0,0],[0,-1,0,0],[0,1,0,-.5],[0,-1,0,-.5],
  [0,0,1,0],[0,0,0,1]
];
const Q=[[0,0,0,0,0,0,0,0,0,1],[0,0,0,0,0,0,0,0,0,1]];
const K=[[32768,32768,-32768,-32768,0,0,0,0,2,0],
         [0,0,0,0,32768,32768,-32768,-32768,2,0]];
const V=[[1,-1,0,0,0,0,0,0,0,0],[0,0,0,0,1,-1,0,0,0,0]];
const H=[[1,1],[-1,-1],[1,-1],[-1,1]],O=[[1,1,-1,-1]];
const weights={E,Q,K,V,H,O};
function attend(input,position=true) {
  a.ok(input.length<=4096);
  const rows=[...input,[0,0]].map(([u,v],i)=>mat(E,[u,v,position?i:0,1]).map(relu));
  const cache=rows.map(x=>[...mat(K,x),...mat(V,x)]);
  const q=mat(Q,rows.at(-1));
  const result=q.map((x,j)=>{
    const logits=cache.map(row=>x*row[j]);
    const top=Math.max(...logits);
    let w=0,y=0;
    for(let i=0;i<cache.length;i++){
      const z=Math.exp(logits[i]-top);
      w+=z;y+=z*cache[i][j+2];
    }
    return y/w;
  });
  const score=mat(O,mat(H,result).map(relu))[0];
  a.ok(Number.isFinite(score));
  return {score,output:Math.abs(score)<=2**-24?0:Math.sign(score)};
}
function compare(buf){
  const rows=buf.toString("utf8").trim().split("\n").map(s=>JSON.parse(s));
  const hash=b=>c.createHash("sha256").update(b).digest("hex");
  const report=bind.report(rows,true),counts={};
  let smallest=Infinity,longest=0,sum=0,coreMistakes=0;
  for(let j=0;j<rows.length;j++){
    const p=report.records[j],r=rows[j];
    longest=Math.max(longest,r.events.length+1);sum+=r.events.length+1;
    const k=p.reason!=="valid"?"invalid":p.target?"binary":"missing";
    const stat=counts[k]??={n:0,ordered:[0,0],no_position:[0,0]};
    stat.n++;
    for(const [name,position] of [["ordered",true],["no_position",false]]){
      const {score,output}=attend(r.events,position);
      stat[name][0]+=Number(output===p.target);
      stat[name][1]+=Number((p.reason==="valid"?output:0)===p.target);
      if(position&&k==="binary")smallest=Math.min(smallest,score*p.target);
    }
    if(k==="binary"&&p.raw.stem!==p.target)coreMistakes++;
  }
  return {input:hash(buf),weight:hash(JSON.stringify(weights)),parameters:Object.values(weights).flat(2).length,
    n:rows.length,frames:sum,peak_kv_bytes:longest*32,counts,smallest,coreMistakes,stem:report.totals};
}
module.exports={weights,attend,compare};
if(require.main===module){
  if(process.argv[2]==="--selftest"){
    for(const u of [-1,1])for(const v of [-1,1]){
      const e=[[-u,0],[-u,0],[u*.5,0],...Array(512).fill([0,0]),[0,v*.5],...Array(63).fill([0,0])];
      for(const r of [e,e.map(([x,y])=>[y,x])]){
        const b=attend(r);
        a.equal(b.output,u*v);a.ok(b.score*u*v>.59);
        a.equal(attend(r,false).output,-u*v);
      }
    }
    a.equal(attend([]).output,0);a.equal(attend([[0,1]]).output,0);
    a.throws(()=>attend(Array(4097).fill([0,0])));
    console.log(JSON.stringify(compare(Buffer.from(bind.developerRows().map(x=>JSON.stringify(x)+"\n").join("")))));
  }else console.log(JSON.stringify(compare(fs.readFileSync(process.argv[2]))));
}
