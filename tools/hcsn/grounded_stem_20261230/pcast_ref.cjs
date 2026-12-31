// Independent unpacking of the archived weights. No FFmpeg, VM or SQL here.
"use strict";
function reference(packet,archive,sha) {
  function need(b,why){if(!b)throw Error(why)}
  const {old,patch,lex,queries}=JSON.parse(packet),book=new Map(lex.map(([id,kind,name])=>[id,[kind,name]]));
  function bytes(raw){
    let a=[],z=0,bits=0;
    for (let x of raw){
      let y="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/".indexOf(x);
      need(y>=0,"base64");
      z=z*64+y; bits+=6;
      if(bits>=8){bits-=8; a.push(z>>bits); z&=(1<<bits)-1}
    }
    need(!bits,"length"); return a;
  }
  const raw=bytes(old),delta=bytes(patch);
  need(raw.length===1017*12&&delta.length===42,"weights");
  function read(i){
    let n=0n;
    for(let j=i*12-1;j>=i*12-12;j--)n=(n<<8n)+BigInt(raw[j]);
    const digits=Array.from({length:27},()=>{let s=n%11n;n/=11n;return Number(s)});
    let q=0,a=0,b=0,c=0;
    for(let p=1;p<=24;p++){
      let s=digits[p-1],x=p%11,y=Math.floor(p/11);
      q+=s*(x*x+y*y);a+=s;b+=s*x;c+=s*y;
    }
    need(!n&&digits[24]===a%11&&digits[25]===b%11&&digits[26]===c%11,"check");
    const words=Array.from({length:8},(_,k)=>digits[3*k]+11*digits[3*k+1]+121*digits[3*k+2]);
    need(words[0]===i,"address");
    return {wire:[...digits,q%11,(b+c)%11],edges:words.slice(1)};
  }
  for(let i=1;i<=1017;i++)read(i);
  const rows=()=>queries.filter(([i])=>read(i).edges[1]!==0).length, before=rows();
  for(let k=0;k<42;k+=14){
    const id=delta[k]+256*delta[k+1];need(id===2+k/14,"patch");
    raw.splice((id-1)*12,12,...delta.slice(k+2,k+14));
  }
  let trace="",calls=0,counts={};
  function visit(i){
    const {wire,edges}=read(i),p=calls++%24;
    wire[p]=(wire[p]+1)%11;
    trace+=JSON.stringify([[i,...wire],[p+1,10,...edges]])+"\n";
    return edges;
  }
  for (let [i] of queries){
    let country=visit(i)[1];need(book.get(country)[0]==="country","country");
    let [kind,r]=book.get(visit(country)[2]);need(kind==="region","region");
    counts[r]=(counts[r]||0)+1;
  }
  let request=Object.keys(counts).sort().map(k=>[k,100,100+10*counts[k]]);
  let stamp=r=>sha(JSON.stringify(r)), plan=stamp(request),prior=JSON.parse(archive);
  need(before===23&&rows()===26&&calls===52,"coverage");
  need(plan===prior.desktop.reply.plan&&plan===prior.android.reply.plan,"archive");
  let permutations=0,distinct=new Set();
  let vals=request.map(x=>x[2]);
  function permute(p,left){
    if(left.length===0){
      need(p.reduce((n,x)=>n+x,0)===860,"total");
      let x=stamp(request.map(([k,b],i)=>[k,b,p[i]]));
      permutations++; distinct.add(x); return;
    }
    left.forEach((v,i)=>permute([...p,v],left.filter((_,j)=>i!==j)));
  }
  permute([],vals);
  need(permutations===720&&distinct.size===360&&distinct.has(plan),"permutations");
  return {before,after:rows(),calls,trace:sha(trace),request,plan,permutations,distinct:distinct.size,
          wrong_same_total:distinct.size-1,seconds:3*6*9,pcm_bytes:3*6*9*32000};
}
if(typeof module!=="undefined"&&require.main===module){
  const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
  const read=f=>fs.readFileSync(path.join(__dirname,f),"utf8");
  const result=reference(read("kroute_packet.json"),read("regional_hosts.json"),
           s=>crypto.createHash("sha256").update(s).digest("hex"));
  console.log(JSON.stringify(result,null,2));
}
