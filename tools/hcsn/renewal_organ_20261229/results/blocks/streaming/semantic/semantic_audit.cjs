'use strict';
function envelope(bank) {
  const span=[232,227,219,207];
  const clamp=a=>Math.min(255,Math.max(0,a));
  const run=(k,v,bit,B,A,n)=>{
    for(let t=0;t<5;t++){
      const [u,r,w,x,y]=(v&&t===0?bank.pulse:bank.cold)[Number(bit&&t===k)];
      B=clamp(Math.floor((u*B+r*A+255*w+127)/255)+n);
      A=clamp(Math.floor((x*A+255*y+127)/255)+n);
    }
    return [B,A];
  };
  const out=[];
  for(let d=0;d<=4;d++)for(let k=0;k<4;k++){
    let [l,a]=bank.start, h=l,b=a;
    for(;;){
      const before=[l,a,h,b].join(',');
      for(let v=0;v<2;v++)for(let q=0;q<2;q++){
        const [L,X]=run(k,v,q,l,a,-d),[H,Y]=run(k,v,q,h,b,d);
        l=Math.min(l,L);h=Math.max(h,H);a=Math.min(a,X);b=Math.max(b,Y);
      }
      if(before===[l,a,h,b].join(','))break;
    }
    const room=[1000,1000,1000];
    for(let v=0;v<2;v++)for(let q=0;q<2;q++){
      const [lowB,lowA]=run(k,v,q,l,a,-d),[highB,highA]=run(k,v,q,h,b,d);
      const cut=bank.threshold[v][v?0:k];
      room[0]=Math.min(room[0],q?lowB-cut:cut-1-highB);
      room[1]=Math.min(room[1],q?span[k]-1-highA:lowA-span[k]);
      for(let start=a;start<=b;start++){
        const last=run(k,v,q,l,start,q?d:-d)[1],score=4*last-start;
        room[2]=Math.min(room[2],q?706-score:score-707);
      }
    }
    if((d<=1 && room[0]<0)||(d<=2 && room[1]<0)||(d<=3 && room[2]<0))throw Error('margin');
    out.push({d,k,box:[l,a,h,b],room});
  }
  // At radius four, test reachable witnesses with a common drift on each frame.
  let failure=null;
  search:for(let k=0;k<4;k++){
    const queue=[{B:bank.start[0],A:bank.start[1],path:[]}],seen=new Set();
    while(queue.length){
      const before=queue.shift();
      if(seen.has(before.A))continue;
      seen.add(before.A);
      for(let v=0;v<2;v++)for(let q=0;q<2;q++)for(let n=-4;n<=4;n++){
        const [B,A]=run(k,v,q,before.B,before.A,n),score=4*A-before.A,path=before.path.concat([[v,q,n]]);
        if(Number(score<707)!==q){failure={k,path,prior:before.A,B,A,score};break search;}
        if(!seen.has(A))queue.push({B,A,path});
      }
    }
  }
  return {out,failure};
}
// Exact discrete observability. No language, board, gold or feedback input.
function audit(bank) {
  const w=bank.scores, names=Object.keys(w);
  const result={};
  function score(n,m){
    let v=n==='process.selector'?bank.selector_bias:0;
    for (let i=0;i<12;i++) v+=w[n][i]*((m>>i)&1);
    return v;
  }
  for(const name of names) {
    let dmin=[],positive=0,constantFlips=0;
    for(let m=2048;m<4096;m++){
      const s=score(name,m);
      positive+=s>0;
      constantFlips+=(s>0)!=(score(name,m-2048)>0);
      // smallest number of mutable bits (0..10) that can flip >0
      const moves=w[name].slice(0,11).map((x,i)=>x*(((m>>i)&1)?-1:1)*(s>0?-1:1))
            .filter(x=>x>0).sort((a,b)=>b-a);
      let gap=s>0?s:1-s, t=0;
      while(t<moves.length && gap>0) gap-=moves[t++];
      const j=gap>0?0:t;
      dmin[j]=(dmin[j]||0)+1;
      for(let i=0;i<11;i++) if((score(name,m^(1<<i))>0)!=(s>0)&&j!==1)throw Error('one-bit');
    }
    result[name]={positive,constantFlips,oneBit:dmin[1]||0,immutable:dmin[0]||0};
  }
  const route={flips:[],omit:0,twice:0,wrongEligibility:0};
  for (let m=0;m<4096;m++) {
    const b=score('process.readout',m)>0, c=score('process.online',m)>0,
          h=score('process.selector',m), r=h>0?c:b;
    if(r!==b)route.flips.push(m);
    route.omit+=r!==(h-bank.selector_bias>0?c:b);
    route.twice+=r!==(h+bank.selector_bias>0?c:b);
    route.wrongEligibility+=(h>0)!==(h-bank.selector_bias>0);
  }
  return {invariant:envelope(bank),eventRange:[2048,4095],result,selectorRange:[0,4095],route};
}
if(typeof module!=='undefined' && require.main===module){
  const bytes=require('node:fs').readFileSync(process.argv[2]);
  if(require('node:crypto').createHash('sha256').update(bytes).digest('hex')!=='73c35fb6a7ac1b566820e04e4a52e4b57f55552d1cf7d90b02e147e51d07c949')throw Error('bank');
  console.log(JSON.stringify(audit(JSON.parse(bytes))));
}
