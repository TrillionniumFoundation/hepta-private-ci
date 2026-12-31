'use strict';
// Aggregate Cartesian projection only. No new sensory records or host actions.
const ensure=x=>{if(!x)throw Error('panel')};
function fromPacket(pkt){
 const b64='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
 function bytes(s){
  const v=[];
  for(let i=0;i<s.length;i+=4){
   const t=[...s.slice(i,i+4)].map(n=>b64.indexOf(n));
   ensure(t.length===4&&t.every(j=>j>=0));
   const w=t.reduce((x,y)=>x*64+y,0);
   v.push(w>>>16,(w>>>8)&255,w&255);
  }
  return v;
 }
 const source=bytes(pkt.old),edits=bytes(pkt.patch);
 ensure(source.length===12204&&edits.length===42);
 for(let i=0;i<42;i+=14){
  const id=edits[i]+256*edits[i+1];ensure(id===2+i/14);
  source.splice(12*(id-1),12,...edits.slice(i+2,i+14));
 }
 const rows=[null];
 for(let i=1;i<=1017;i++){
  let x=0n;
  for(let j=i*12-1;j>=(i-1)*12;j--)x=x*256n+BigInt(source[j]);
  const d=Array.from({length:27},()=>{let y=x%11n;x/=11n;return Number(y)});
  ensure(!x);
  const words=Array.from({length:8},(_,j)=>d[3*j]+11*d[3*j+1]+121*d[3*j+2]);
  ensure(words[0]===i);
  for(let j=0;j<3;j++)ensure(d.slice(0,24).reduce((s,v,t)=>s+v*[1,(t+1)%11,Math.floor((t+1)/11)][j],0)%11===d[24+j]);
  rows.push(words);
 }
 const lex=Object.fromEntries(pkt.lex.map(([i,t])=>[i,t]));
 return pkt.queries.map(([id])=>{
  const c=rows[id][2],[,,,z,m]=rows[c];
  ensure(lex[c]==='country'&&lex[z]==='region'&&lex[m]==='money');
  return 2*((id+c+z+m)%5)+1;
 });
}
function derive(packet,V,A){
 const keys=fromPacket(packet),results=[];
 ensure(keys.length===26&&V.seal===A.image_seal);
 for(const [img,voice] of [['scan_theta.full','edited'],['static.full','plain_dp_static'],['cautious','consistent']]){
  const v=V.arms[img].true_by_pred_then_reject,a=A.audio[voice].true_by_pred_then_reject;
  const sum=r=>r.reduce((i,j)=>i+j);
  ensure(a.every(row=>sum(row)===60)&&sum(v.map(sum))===2007);
  for(const mode of ['single','repeat','coded']){
   let correct=0,wrong=0,unsafe=0;
   const reps=mode==='single'?1:mode==='repeat'?59:60;
   const matched=2007*60*reps*keys.length;
   for(const k of keys)for(let i=0;i<10;i++)for(let j=0;j<10;j++)for(let x=0;x<10;x++){
    const check=mode==='single'?1:mode==='repeat'?Math.max(0,a[j][x]-1):a[(10+k-j)%10][(10+k-x)%10];
    const n=v[i][x]*a[j][x]*check;
    if(i!==j)unsafe+=n;
    else if(i===x)correct+=n;
    else wrong+=n;
   }
   results.push({img,voice,mode,matched,conflicts:matched*9,correct,wrong,unsafe});
  }
 }
 ensure(results[0].correct===58793*26&&results[0].wrong===494*26&&results[0].unsafe===51242*26);
 return {keys,results};
}
module.exports=derive;
if(require.main===module)console.log(JSON.stringify(derive(require('./kroute_packet.json'),require('./morph_usps_results.json'),require('./duet_results.json')),null,2));
