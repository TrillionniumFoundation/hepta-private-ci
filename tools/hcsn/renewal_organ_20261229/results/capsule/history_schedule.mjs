// Fixed, synthetic, historical public schedules. Only public.json is decoded.
export const analyse=async (readGit,digest)=>{
let solve=(s,cap=4,myopic=false)=>{
const U=2000,N=s.deadline,check=x=>{if(!x)throw Error("domain")};
const integer=x=>{check(Math.abs(x-Math.round(x))<1e-9);return Math.round(x)};
const dt=s.duration.map(v=>integer(v*30)),cache=new Map();
const terminal=[0,0,0,0,0,0,0];
const choose=(a,b)=>a[0]>=b[0]?a:b;
function step(job,t,b,u,v,m){
 if(job===2||t>=N)return terminal;
 if(u>v)[u,v]=[v,u];
 let key=[job,t,b,u,v,m].join(',');
 if(cache.has(key))return cache.get(key);
 let z=(job?1:2)*20**b,den=z*(u+v),best=terminal;
 if(t+1<N){
  let next=step(job,t+1,b,u,v,m),cost=dt[t]*den;
  best=choose(best,[next[0]-cost,next[1]-cost,next[2],next[3],next[4],next[5]+cost,1]);
  if(b>0&&m<cap){
   let k=integer(20*s.reliability[job][t]),l=20-k,fee=integer(U*1.5*s.price[job][t])*den;
   let x=step(job,t+1,b-1,u*k,v*l,m+1),y=step(job,t+1,b-1,u*l,v*k,m+1);
   let a=x.map((v,i)=>v+y[i]);
   best=choose(best,[a[0]-fee-cost,a[1]-fee-cost,a[2]+den,a[3],a[4]+fee,a[5]+cost,2]);
  }
 }
 let outcome=U*z*Math.abs(v-u),cost=(dt[t]+(dt[t+1]||0))*den;
 let cont=step(job+1,t+2,b,1,1,0).map(w=>w*(u+v));
 best=choose(best,[outcome-cost+(myopic?0:cont[0]),outcome-cost+cont[1],cont[2],den+cont[3],cont[4],cost+cont[5],3]);
 check(best.every(Number.isSafeInteger));cache.set(key,best);return best
}
let x=step(0,0,s.budget,1,1,0),f=20**(4-s.budget);
return [...x.slice(1,6).map(v=>f*v),x[6],cache.size]
};
let secondary=(s,cap=4,myopic=false)=>{
let memo=new Map();
function F(job,i,n,l,r,d){
 if(job===2||i>=s.deadline)return [0,0];
 let key=[job,i,n,l,r,d].join(',');if(memo.has(key))return memo.get(key);
 let x=Math.max(l,r)/(l+r),dt=.015*s.duration[i],single=2*x-1-dt-.015*(s.duration[i+1]||0),y=F(job+1,i+2,n,1,1,0);
 let choices=[[0,0],[single+(myopic?0:y[0]),single+y[1]]];
 if(i+1<s.deadline){
  choices.splice(1,0,F(job,i+1,n,l,r,d).map(t=>t-dt));
  if(n>0&&d<cap){
    let p=s.reliability[job][i],a=Math.round(20*p),b=20-a;
    let W=(l*a+r*b)/(20*(l+r)),L=F(job,i+1,n-1,l*a,r*b,d+1),R=F(job,i+1,n-1,l*b,r*a,d+1);
    choices.splice(2,0,L.map((z,k)=>W*z+(1-W)*R[k]-dt-1.5*s.price[job][i]))
  }
 }
 let best=choices[0];for(let c of choices)if(c[0]>best[0]+1e-12)best=c;
 memo.set(key,best);return best
}
return F(0,0,s.budget,1,1,0)[1]
};
let linear=s=>{
let n=s.deadline;
if(s.budget<2)throw Error("budget");
let delay=[0];for(let d of s.duration)delay.push(delay.at(-1)+Math.round(30*d));
let value=(job,t)=>Math.abs(200*Math.round(20*s.reliability[job][t])-2000)-Math.round(3000*s.price[job][t]);
let A=0,a1=0,a2=0,B=0,best=0;
for(let t=0;t<n;t++){
 best=Math.max(best,Math.max(A,B)-delay[Math.min(t+2,n)]);
 if(t>=2)B=Math.max(B,a2+value(1,t));
 [a2,a1,A]=[a1,A,Math.max(A,value(0,t))];
}
return best
};
let parse=(buf,split,seed)=>{
const check=(b,m)=>{if(!b)throw Error(m)};
let out=[],seen=new Set(),at=0,n=0;
for(;at+512<=buf.length;){
 let data=buf.subarray(at,at+512);if(data.every(x=>!x))break;
 let txt=(i,j)=>String.fromCharCode(...data.subarray(i,j)).split('\x00')[0];
 let oct=(i,j)=>{let v=txt(i,j).trim();check(/^[0-7]+$/.test(v),"octal");return parseInt(v,8)};
 let size=oct(124,136),sum=oct(148,156),kind=txt(156,157),name=txt(0,100),s=0;
 data.forEach((x,i)=>s+=i>=148&&i<156?32:x);
 check(s===sum&&size<=100000&&at+512+size<=buf.length,"header");n++;
 at+=512;
 if(name.endsWith('/public.json')){
  check(kind==='0'&&size<=5000,"public");
  let input=JSON.parse(String.fromCharCode(...buf.subarray(at,at+size)));
  let {id,deadline,budget,reliability,price,duration}=input;
  check(typeof id==="string"&&id.startsWith(split+"_seed"+seed+"_")&&name.endsWith(id+"/public.json")&&!seen.has(id),"id");seen.add(id);
  let ood=split==='ood',rates=ood?[.55,.7,.85]:[.6,.75,.9],prices=ood?[.025,.06,.12]:[.015,.04,.09],steps=ood?[.2,.8,2]:[.4,1,1.6];
  let v=(a,b)=>a.length===deadline&&a.every(t=>b.includes(t));
  check([6,8,10].includes(deadline)&&[2,3,4].includes(budget)&&v(duration,steps)&&reliability.length===2&&price.length===2&&reliability.every(a=>v(a,rates))&&price.every(a=>v(a,prices)),"schedule");
  out.push({deadline,budget,reliability,price,duration})
 }
 at+=Math.ceil(size/512)*512
}
check(out.length===64&&at+1024<=buf.length&&buf.subarray(at).every(x=>x===0),"complete "+out.length);
return {schedules:out,tar_headers:n}
};
let {gz}=(()=>{
const ck=(ok)=>{if(!ok)throw Error('compressed data validation')};
const crc=new Uint32Array(256);
for(let a=0;a<256;a++){let x=a;for(let i=0;i<8;i++)x=(x>>>1)^((x&1)?0xedb88320:0);crc[a]=x}
function crc32(arr){let h=-1;for(let i=0;i<arr.length;i++)h=(h>>>8)^crc[(h^arr[i])&255];return (~h)>>>0}
function inflate(buf,size,checksum,max=2<<20){
 ck(Number.isInteger(size)&&size>=0&&size<=max);
 const out=new Uint8Array(size);
 let pos=0,bits=0,acc=0,n=0;
 function take(k){while(bits<k){ck(pos<buf.length);acc|=buf[pos++]<<bits;bits+=8}let v=acc&((1<<k)-1);bits-=k;acc>>>=k;return v}
 function tree(width){
  let lens=new Uint16Array(16),paths=new Uint16Array(16);
  for(let x of width)if(x)lens[x]++;
  let top=0,av=0;
  for(let i=1;i<=15;i++){av=(av+lens[i-1])<<1;paths[i]=av;if(lens[i])top=i;ck(av+lens[i]<=1<<i)}
  let lookup=new Uint16Array(1<<top);
  width.forEach((len,sym)=>{
    if(!len)return;let y=0,x=paths[len]++;
    for(let j=0;j<len;j++){y=(y<<1)|(x&1);x>>>=1}
    for(let j=y;j<lookup.length;j+=1<<len)lookup[j]=(sym<<4)|len
  })
  return ()=>{while(bits<top&&pos<buf.length){acc|=buf[pos++]<<bits;bits+=8}let t=lookup[acc&(lookup.length-1)];ck(t&&(t&15)<=bits);take(t&15);return t>>>4}
 }
 let last=false;
 const base=[3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,35,43,51,59,67,83,99,115,131,163,195,227,258];
 do{
  last=take(1);let kind=take(2);ck(kind!==3)
  if(!kind){take(bits%8);let len=take(16);ck((len^take(16))===65535&&n+len<=size);for(let j=0;j<len;j++)out[n++]=take(8);continue}
  let symbols,distances;
  if(kind===1){
   symbols=tree(Array.from({length:288},(_,i)=>i<144?8:i<256?9:i<280?7:8));distances=tree(Array(32).fill(5))
  }else{
   let nl=take(5)+257,nd=take(5)+1,nc=take(4)+4;
   let order=[16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15],w=Array(19).fill(0);
   for(let j=0;j<nc;j++)w[order[j]]=take(3);
   let get=tree(w),lens=[];
   while(lens.length<nl+nd){
    let k=get();if(k<16)lens.push(k);
    else {if(k===16)ck(lens.length>0);let count=k===16?take(2)+3:k===17?take(3)+3:take(7)+11;
     lens.push(...Array(count).fill(k===16?lens[lens.length-1]:0))}
   }
   ck(lens.length===nl+nd&&lens[256]!==0);symbols=tree(lens.slice(0,nl));distances=tree(lens.slice(nl))
  }
  for(;;){
   let k=symbols();if(k===256)break;
   if(k<256){ck(n<size);out[n++]=k;continue}
   ck(k<=285);let j=k-257,len=base[j]+take(j<8||j===28?0:(j>>2)-1);
   let i=distances();ck(i<30);let width=(i>>1)-1;
   let distance=i<4?i+1:((2+(i&1))<<width)+1+take(width);
   ck(distance<=n&&n+len<=size);
   for(let z=0;z<len;z++){out[n]=out[n-distance];n++}
  }
 }while(!last);
 ck(n===size&&pos===buf.length&&crc32(out)===checksum);
 return out
}
function gz(buf){
 let m=new DataView(buf.buffer,buf.byteOffset,buf.byteLength);
 ck(buf[0]===31&&buf[1]===139&&buf[2]===8&&(buf[3]&~(8|16|2))===0);
 let off=10;for(let flag of [8,16])if(buf[3]&flag){while(buf[off])off++;off++}if(buf[3]&2)off+=2;
 return inflate(buf.subarray(off,-8),m.getUint32(buf.length-4,true),m.getUint32(buf.length-8,true))
}
function zip(buf,key){
 let m=new DataView(buf.buffer,buf.byteOffset,buf.byteLength),u32=i=>m.getUint32(i,true),u16=i=>m.getUint16(i,true),i=buf.length-22;
 while(i>0&&u32(i)!==0x06054b50)i--;
 ck(i>0&&u16(i+10)<100);
 let where=u32(i+16),n=u16(i+10)
 for(let j=0;j<n;j++){
  ck(u32(where)===0x02014b50);
  let len=u16(where+28),path=String.fromCharCode(...buf.subarray(where+46,where+46+len));
  if(path===key){
    let pos=u32(where+42);ck(u32(pos)===0x04034b50);
    let start=pos+30+u16(pos+26)+u16(pos+28),z=buf.subarray(start,start+u32(where+20)),how=u16(where+10);
    ck((how===0||how===8)&&z.length===u32(where+20));
    if(how===0){ck(crc32(z)===u32(where+16));return z}
    return inflate(z,u32(where+24),u32(where+16),10<<20)
  }
  where+=46+len+u16(where+30)+u16(where+32)
 }
 throw Error('missing item')
}
return {inflate,gz,zip,crc32}
})();
let refs=[["P10041","34b212e6a070d0b92fe4574c18ecf1942aade9a5",49615,"dbc17dc88970c3775dae4170e8f283437b9f1fcc43c9f09c29a46fa9d1cb19fe","ood",61031],["P10042","80a0e7793c5fc2197b6021ed12eec4adcd4a35bc",29852,"a053ee115889c20311f27e413944ae7c0af709dcab3da16ef71c1d754d12e55a","test",61031],["P10043","45218b85eed175bcbdda1207bef3b9ff618bd2d2",51549,"f66c7e88b352128d2f75cf6b72cf400abad00f574814fccb9ed1f0a237bca182","ood",61037],["P10044","3786eccf411a700ea0850a801c552f985dff051c",30589,"397247eae6bef54fab58dd6d709a7fcc7cd6a74114dea6ce4ff94a016a6d8c3a","test",61037],["P10045","0868fe4d1f6dd76487af3a0c5111f48d3328d24b",48990,"ada0bd6e8463263f842e644b1d7ac2d8b7183b89e19881f7d537c0e3a1ebf4ff","ood",61043],["P10046","2cd242f3e54ebc1bd686f4308cb7aa2b07556738",30396,"96acd45ce2958f734204344a41bbc36a9c135cfc15e0104547a836af92921b95","test",61043],["P10047","6df73fd3826e196fef13701e840e61ce96ca427e",48167,"1a8cbf1694aedd535b8ee3bfad2c32b2549567774c5402fa145d262381a35b75","ood",61049],["P10048","671e927177ff3bbd77466aa07c6b23cf5b1521e0",29993,"2e425380888142931b6ae7496d0a04d2b329e3ebb85dbf739ed4c40d8d45e651","test",61049],["P10049","3b7a2d1e390332141924058e2886c3e512372002",49715,"cef581c38feaf6239d433498b424145336accd9ff22aeecc9fc2a6eee29de60f","ood",61057],["P10050","a5ceba8f83e886f7d8222886bec94420ca7dd729",30806,"dbb28506b3963ff80e3f5b9ea777e99992d7be21790c83f9a2a3431b9d241443","test",61057]];
let report={tip:"452bdc162b5f4543e9b4c0204a658b54456eb142",refs,rows:[],labels_read:0,utility_denom:1280000000,count_denom:640000,max_float_error:0,methods:['stop','one','two','three','full','myopic'],cases:0};
let check=(b,m)=>{if(!b)throw Error(m)};
let groups={};for(let [id,b,n,h,split,seed]of refs){
 let u=await readGit(b);check(u.length===n&&digest(u)===h,"hash");
 let {schedules,tar_headers}=parse(gz(u),split,seed),seedRows=[];
 for(let s of schedules){
  let compact=linear(s);
  let methods=report.methods.map((m,k)=>solve(s,k===5?4:k,m==='myopic'));
  for(let [j,v]of methods.entries()){
   let other=secondary(s,j===5?4:j,j===5);
   let err=Math.abs(other-v[0]/report.utility_denom);report.max_float_error=Math.max(report.max_float_error,err);
   check(err<1e-12,"cross");
  }
  check(compact*640000===methods[1][0],"closed form");
  check(methods[1][0]===methods[2][0],"second read");
  check(methods[4][0]>=methods[3][0]&&methods[3][0]>=methods[2][0]&&methods[4][0]>=methods[5][0],"optimal");
  seedRows.push(methods);report.cases++;
 }
 let gs=groups[split]??=[];gs.push(...seedRows);
 report.rows.push({id,split,seed,tar_headers,summary:summarise(seedRows)})
}
function summarise(rows){
 let measurements=report.methods.map((m,j)=>{
   let cells=rows.map(z=>z[j]),total=Array.from({length:7},(_,k)=>cells.reduce((s,r)=>s+r[k],0));
   let byAction=[0,1,2,3].map(a=>cells.filter(x=>x[5]===a).length);
   return {m,total:[...total.slice(0,5),total[6]],byAction};
 });
 let paired={};
 for(let [j,k]of [[2,1],[3,2],[4,3],[4,1],[4,5]]){
  let diff=rows.map(z=>z[j][0]-z[k][0]);
  paired[report.methods[j]+"_minus_"+report.methods[k]]={positive:diff.filter(x=>x>0).length,total:diff.reduce((u,v)=>u+v,0),max:Math.max(...diff),min:Math.min(...diff),changed_read_count:rows.filter(z=>z[j][1]!==z[k][1]).length};
 }
 return {N:rows.length,measurements,paired};
}
report.summary=Object.fromEntries(Object.entries(groups).map(([k,z])=>[k,summarise(z)]));
check(report.cases===640,"cases");
let x={deadline:3,duration:[1,1,1],budget:2,reliability:[[.6,.6,.6],[.6,.6,.6]],price:[[.004,.004,.004],[.004,.004,.004]]};
report.counterexample={spec:x,one:solve(x,1)[0],two:solve(x,2)[0]};check(report.counterexample.two>report.counterexample.one,"cost boundary");
return report
};
export function advance(ordered,previous,refs,shaText){
 if(ordered.length!==44762||new Set(ordered).size!==44762||ordered.some((o,k)=>!/^[a-f0-9]{40}$/.test(o)||k>0&&o<=ordered[k-1]))throw Error("ledger");
 function collect(bits){
  let keep=[],left=[];
  for(let i=0;i<ordered.length;i++)(bits&(1n<<BigInt(i))?left:keep).push(ordered[i]);
  return {covered:keep.length,remaining:left.length,covered_ids_sha256:shaText(JSON.stringify(keep)),remaining_ids_sha256:shaText(JSON.stringify(left)),remaining_zero_based_ledger_hex:bits.toString(16)}
 }
 let mask=BigInt("0x"+previous.remaining_zero_based_ledger_hex),before=collect(mask);
 if(previous.covered!==41704||before.remaining_ids_sha256!==previous.remaining_ids_sha256||before.covered_ids_sha256!==previous.covered_ids_sha256||before.covered!==previous.covered)throw Error("predecessor");
 for(let [,oid]of refs){
  let k=ordered.indexOf(oid);if(k<0||!(mask&(1n<<BigInt(k))))throw Error("not new");
  mask^=1n<<BigInt(k);
 }
 return {prior:before.covered,added:refs.length,...collect(mask)}
}

