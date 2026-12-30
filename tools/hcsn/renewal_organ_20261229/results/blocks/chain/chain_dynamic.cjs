// Causal dynamic selector. All inputs from the old shadow, no target/feedback access.
function dynamic(compile,Z,initial,permit){
 const C=compile(Z,initial,permit);
 function reaches([x,z],[v,w]){
  let t=(v-x)/36;
  if(t<=0||!Number.isInteger(t))return false;
  let a=Math.min(z,w),b=Math.max(z,w);
  while(t--){
   let h=a;for(let u of Z)if(u<=a+35&&u>h)h=u;
   if(h>=b)return true;
   if(h===a)break;a=h
  }
  return false
 }
 const start=initial.map(()=>null);
 function move(state,a,want){
  if(![0,1].includes(want)||state.length!==start.length)throw Error('request');
  const [i,x,,z]=a,addr=[x,z],rest=state.filter((v,j)=>v&&i!==j);
  const yes=rest.some(v=>v[2]&&reaches(v,addr));
  const no=C.map(a)[1]===x||rest.some(v=>!v[2]&&reaches(addr,v));
  if(yes&&no)throw Error('invalid causal ledger');
  const bit=yes?1:no?0:want;
  return {cmd:[i,x+bit,26,z],state:state.map((v,j)=>i===j?[x,z,bit]:v),
          result:bit===want?'requested':bit?'forced_on':'forced_off'}
 }
 return {start,move}
}
function verifyDynamic(core){
 const {compile,keep}=core,P=x=>[x,26,0],I=[P(-256),P(-128),P(128)];
 const X=[1,37,73],ctl=dynamic(compile,[0],I);
 const must=(v,k)=>{if(!v)throw Error(k)};
 const ok=(p,q)=>Math.abs(p-q)>=36;
 const yes=(m,edited)=>(m&1?2:0)+(m&2?2:0)+(m&512?edited?6:2:0)-7>0;
 let opened=0;
 for(let m=2048;m<4096;m++){
   must(!yes(m,false),'initial');
   if(yes(m,true))opened++
 }
 must(opened===768,'edited');
 const Q=[ctl.start],seen=new Set([JSON.stringify(Q[0])]);
 const stats={requested:0,forced_on:0,forced_off:0};
 for(let state of Q)for(let i=0;i<3;i++)for(let x of X){
   if(state.some((v,j)=>i!==j&&!ok(x,v?v[0]:I[j][0])))continue;
   for(let r of [0,1]){
    const u=ctl.move(state,[i,...P(x)],Number(yes(2049+r*512,true)));
    const t=u.cmd[1];
    must(keep(P(x),P(t)),'safegrid');
    must(!state.some((v,j)=>i!==j&&!ok(t,v?v[0]+v[2]:I[j][0])),'collision');
    const compatible=[];
    // Independent enumeration of the 8 static assignments.
    for(let k=0;k<8;k++){
      const bits=X.map((x,j)=>k>>j&1);
      if(bits[0]>bits[1]||bits[1]>bits[2])continue;
      if(state.every((v,j)=>j===i||!v||v[2]===bits[X.indexOf(v[0])]))
       compatible.push(bits[X.indexOf(x)])
    }
    must(compatible.includes(t-x)&&(!compatible.includes(r)||t-x===r),'availability');
    stats[u.result]++;
    const key=JSON.stringify(u.state);
    if(!seen.has(key)){seen.add(key);Q.push(u.state)}
   }
 }
 function replay(order){
   let s=ctl.start,c=[];
   for(let [i,x,r]of order){let u=ctl.move(s,[i,...P(x)],r);c.push(u.cmd[1]);s=u.state}
   return c
 }
 const blind=[[0,1,1],[1,73,0],[2,37,0]],opposite=[blind[1],blind[0],[2,37,1]];
 must(!ok(2,37)&&!ok(73,38)&&ok(2,73),'blind trap');
 let a=replay(blind),b=replay(opposite);
 must(a.join()==='2,74,38'&&b.join()==='73,1,37','causal correction');
 return {opened,states:seen.size,transitions:stats,online:[a,b]}
}
if(typeof module!=='undefined'&&typeof require!=='undefined'){
 module.exports={dynamic,verifyDynamic};
 if(require.main===module)console.log(JSON.stringify(verifyDynamic(require('./chain_shadow.cjs')),null,1))
}
