// Digest-locked archive audit and developer-set readout bound. No archived code is loaded.
export const analyse=async (readGit,digest)=>{
const archive=(buf,codec)=>{
 let ck=v=>{if(!v)throw Error("malformed archive")};
 let view=new DataView(buf.buffer,buf.byteOffset,buf.byteLength),i16=i=>view.getUint16(i,true),i32=i=>view.getUint32(i,true);
 let last=buf.length-22;
 while(last>0&&i32(last)!==0x06054b50)last--;
 ck(last>0&&last+22+i16(last+20)===buf.length&&i16(last+4)===0&&i16(last+6)===0);
 let n=i16(last+10),cd=i32(last+16),end=cd+i32(last+12);
 ck(n<=10000&&i16(last+8)===n&&cd<last&&end===last);
 let items=[],names=new Set(),offsets=[];
 let name=(at,n)=>String.fromCharCode(...buf.subarray(at,at+n));
 for(let j=0;j<n;j++){
  ck(i32(cd)===0x02014b50&&i16(cd+28)<4096);
  let path=name(cd+46,i16(cd+28)),method=i16(cd+10),crc=i32(cd+16),size=i32(cd+24),packed=i32(cd+20),flag=i16(cd+8);
  ck(path&&!names.has(path)&&[0,8].includes(method)&&!(flag&1));names.add(path);
  let local=i32(cd+42),from=local+30+i16(local+26)+i16(local+28);
  ck(i32(local)===0x04034b50&&name(local+30,i16(local+26))===path&&from+packed<=i32(last+16)&&i16(local+6)===flag&&i16(local+8)===method);
  if(!(flag&8)){ck(i32(local+14)===crc&&[packed,4294967295].includes(i32(local+18))&&[size,4294967295].includes(i32(local+22)))}
  offsets.push([local,from+packed]);items.push({path,size,packed,method,crc,from});
  cd+=46+i16(cd+28)+i16(cd+30)+i16(cd+32)
 }
 ck(cd===last);offsets.sort((a,b)=>a[0]-b[0]);for(let k=1;k<offsets.length;k++)ck(offsets[k][0]>=offsets[k-1][1]);
 const extract=k=>{
  let it=typeof k==="string"?items.find(x=>x.path===k):k;
  ck(it&&items.includes(it)&&it.size<=16<<20);
  let input=buf.subarray(it.from,it.from+it.packed);
  if(it.method===0){ck(it.size===input.length&&codec.crc32(input)===it.crc);return input}
  return codec.inflate(input,it.size,it.crc,16<<20)
 };
 return {items,extract}
};
const codec=(()=>{
const ck=(ok)=>{if(!ok)throw Error('compressed data validation')};
const crc=new Uint32Array(256);
for(let a=0;a<256;a++){let x=a;for(let i=0;i<8;i++)x=(x>>>1)^((x&1)?0xedb88320:0);crc[a]=x}
function crc32(arr){let h=-1;for(let i=0;i<arr.length;i++)h=(h>>>8)^crc[(h^arr[i])&255];return (~h)>>>0}
function inflate(buf,size,checksum,max=30<<20){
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
const reconstruct=(raw,digest)=>{
 const ck=b=>{if(!b)throw Error("numeric section mismatch")};
 const view=b=>new DataView(b.buffer,b.byteOffset,b.byteLength);
 const hex=b=>Array.from(b,x=>x.toString(16).padStart(2,"0")).join("");
 const v=view(raw);
 ck(String.fromCharCode(...raw.subarray(0,8))==="HCSNN128"&&v.getUint16(8,true)===1&&v.getUint16(10,true)===0x4c45&&v.getUint16(12,true)===5&&v.getUint16(14,true)===236);
 ck(hex(raw.subarray(-32))===digest(raw.subarray(0,-32)));
 let s=[],off=236;
 for(let k=0;k<5;k++){
  let a=16+44*k;
  ck(v.getUint16(a,true)===k+1&&!v.getUint16(a+2,true));
  let l=Number(v.getBigUint64(a+4,true)),u=raw.subarray(off,off+l);
  ck(u.length===l&&digest(u)===hex(raw.subarray(a+12,a+44)));
  s.push(u);off+=l
 }
 ck(off===raw.length-32&&s[1].length===8*(Number(view(s[1]).getBigUint64(0,true))+1));
 let vars=s[1].subarray(8),M=view(s[3]),P=view(s[2]),nm=M.getUint32(0,true),nt=P.getUint32(0,true);
 ck(nm<128&&nt<1024);let matrices=new Map(),p=4,nnz=0;
 for(let i=0;i<nm;i++){
  let key=hex(s[3].subarray(p,p+32));p+=32;
  let begin=p,n=M.getUint32(p,true),count=Number(M.getBigUint64(p+4,true));p+=12;
  ck(n>0&&n<=512&&count<=n*n);nnz+=count;
  let a=Array.from({length:n+1},(_,j)=>Number(M.getBigUint64(p+j*8,true)));p+=8*(n+1);
  ck(a[0]===0&&a[n]===count&&a.every((t,j)=>!j||t>=a[j-1]));
  let grid=new Uint8Array(n*n*8);
  for(let j=0;j<n;j++){
    let z=-1;
    for(let k=a[j];k<a[j+1];k++){
     let c=M.getUint32(p+4*k,true),pos=p+4*count+k*8;
     ck(c>z&&c<n&&Number.isFinite(M.getFloat64(pos,true)));z=c;
     grid.set(s[3].subarray(pos,pos+8),8*(n*j+c))
    }
  }
  p+=count*12;ck(key===digest(s[3].subarray(begin,p))&&!matrices.has(key));
  matrices.set(key,{n,grid})
 }
 ck(p===M.byteLength);let seq=[vars];p=4;
 for(let k=0;k<nt;k++){
  let key=hex(s[2].subarray(p+76,p+108));p+=108;
  let mat=matrices.get(key);ck(mat);
  let {n,grid}=mat;seq.push(s[2].subarray(p,p+40*n),grid,s[2].subarray(p+40*n,p+48*n));p+=48*n
 }
 let n=seq.reduce((v,x)=>v+x.length,0);ck(p===P.byteLength&&n<=16<<20);
 let buf=new Uint8Array(n);p=0;for(let x of seq){buf.set(x,p);p+=x.length}
 let numeric=view(buf),nonzero=0;for(let j=0;j<n;j+=8){let y=numeric.getFloat64(j,true);ck(Number.isFinite(y));nonzero+=y!==0}
 return {buf,summary:{packets:nt,operators:nm,nnz,nonzero,coordinates:n/8,scalars:vars.length/8,dense_sha256:digest(buf),packed_sha256:digest(raw),packed_bytes:raw.length}}
};
const compare=(curves,fresh,other)=>{
const bound=cm=>{
 const dim=11,size=1<<dim,K=1n<<36n;
 if(cm.length!==dim||cm.some(r=>r.length!==dim||r.some(v=>!Number.isSafeInteger(v)||v<0)))throw Error("counts");
 let sum=arr=>arr.reduce((x,y)=>x+y,0);
 let base=cm.map(sum),col=base.map((_,j)=>sum(cm.map(r=>r[j])));
 let n=sum(base);if(n!==31952)throw Error("size");
 let acc=sum(base.map((_,i)=>cm[i][i]))/n;
 let pred=sum(base.map((_,i)=>Math.max(...cm.map(r=>r[i]))));
 let contributions=base.map((_,i)=>2*cm[i][i]/(base[i]+col[i]||1)),f1=sum(contributions)/dim;
 let d=new Float64Array(size).fill(-Infinity);d[0]=0;
 let cols=new Float64Array(size),independent=0;
 for(let i=1;i<size;i++)cols[i]=cols[i&(i-1)]+col[31-Math.clz32(i&-i)];
 for(let j=0;j<dim;j++){
   let w=new Float64Array(size),p=new Float64Array(size);
   for(let i=1;i<size;i++){
    p[i]=p[i&(i-1)]+cm[j][31-Math.clz32(i&-i)];
    w[i]=Number(BigInt(2*p[i])*K/BigInt(base[j]+cols[i]||1));
   }
   independent+=Math.max(...w);
   let next=new Float64Array(size);
   for(let z=0;z<size;z++){
    let max=d[z];
    for(let i=z;i;i=(i-1)&z){let value=d[z^i]+w[i];if(value>max)max=value}
    next[z]=max
   }
   d=next
 }
 let best=d[size-1],denom=Number(K)*dim;
 return {events:n,exchangeable_scaled_floor:independent,exchangeable_upper:(independent+dim)/denom,accuracy:acc,accuracy_upper:pred/n,macro_f1:f1,scaled_floor:best,denominator:denom,macro_f1_lower:best/denom,macro_f1_upper:(best+dim)/denom,nonempty_predicted:col.filter(Boolean).length}
},sum=x=>x.reduce((a,b)=>a+b,0),mean=x=>sum(x)/x.length;
const check=(b,m)=>{if(!b)throw Error(m)},same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
check(curves.confirmation_access===false&&other.confirmation_access===false&&fresh.confirmation_E_access===false,"no E");
let counts=curves.observations[0].development.confusion_matrix.map(sum),phase=new Map(),classes=11,maxerr=0,basecurves=0,original_epochs=0,continuation_epochs=0,nominal={},all={};
for(let o of curves.observations){
 let d=o.development,m=d.confusion_matrix;
 check(m.length===classes&&m.every(row=>row.length===classes&&row.every(v=>Number.isInteger(v)&&v>=0))&&same(counts,m.map(sum))&&d.events===sum(counts)&&d.events===31952,"matrix");
 let a=sum(m.map((r,j)=>r[j]))/sum(counts),f=mean(counts.map((v,k)=>2*m[k][k]/(v+sum(m.map(r=>r[k]))||1)));
 maxerr=Math.max(maxerr,Math.abs(a-d.accuracy),Math.abs(f-d.macro_f1_11_classes));
 if(o.kind==="development_before")basecurves++;else if(o.phase==="C1")continuation_epochs++;else original_epochs++;
 let k=[o.name,o.phase,o.epoch].join(":");check(!phase.has(k),"repeated epoch");phase.set(k,o);
 if(o.arm==="hcsn"){
  let k=String(o.seed),z=all[k]??={runs:0,maximum_f1:0,maximum_bound:0,maximum_accuracy:0,maximum_accuracy_bound:0,max_exchangeable:0,max_exchangeable_scaled_floor:0};
  let w=bound(m);z.runs++;z.max_exchangeable=Math.max(z.max_exchangeable,w.exchangeable_upper);z.max_exchangeable_scaled_floor=Math.max(z.max_exchangeable_scaled_floor,w.exchangeable_scaled_floor);z.maximum_f1=Math.max(z.maximum_f1,w.macro_f1);z.maximum_bound=Math.max(z.maximum_bound,w.macro_f1_upper);
  z.maximum_accuracy=Math.max(z.maximum_accuracy,a);z.maximum_accuracy_bound=Math.max(z.maximum_accuracy_bound,w.accuracy_upper)
 }
}
check(maxerr<2e-14,"error");
let fit=new Map(curves.fits.map(v=>[[v.name,v.phase].join(":"),v]));
let hcsn={};
for(let e of fresh.entries){
 let r=e.result,w=fit.get(e.name+":original"),hit=phase.get([e.name,"original",r.best_epoch].join(":"));
 check(r.backward_calls===0&&r.optimizer_operations===0&&r.confirmation_E_access===false,"forward");
 check(hit&&w.status==="budget_exhausted"&&w.best_epoch===r.best_epoch&&w.selected_development===null&&e.original_training_adequacy===false,"qualification");
 check(same(hit.development.confusion_matrix,r.fresh_development.confusion_matrix),"match");
 let z=bound(r.fresh_development.confusion_matrix);
 check(Math.abs(z.macro_f1-r.expected_development.macro_f1_11_classes)<1e-14,"f1");
 let rate=e.name.split("-lr").at(-1);(hcsn[rate]??=[]).push({seed:w.seed,best_epoch:w.best_epoch,updates:w.main_updates,...z});
}
let baseline={};
for(let arm of other.core_fixed_LR_table){
 let values=[],acc=[],floor=0;
 for(let sample of arm.individual_seeds){
  let key=sample.name+":"+sample.selected_phase,w=fit.get(key);
  check(w,"missing fit "+key);
  let o=phase.get(key+":"+w.best_epoch);
  check(o,"missing row");
  let d=o.development;check(Math.abs(d.macro_f1_11_classes-sample.D_metrics.macro_f1_11_classes)<1e-14,"baseline");
  let cm=d.confusion_matrix;
  for(let i=0;i<11;i++)floor+=Number((BigInt(2*cm[i][i])<<36n)/BigInt(counts[i]+sum(cm.map(r=>r[i]))));
  values.push(d.macro_f1_11_classes);acc.push(d.accuracy)
 }
 check(Math.abs(mean(values)-arm.D_three_seed_mean.macro_f1_11_classes)<1e-14&&Math.abs(mean(acc)-arm.D_three_seed_mean.accuracy)<1e-14,"mean");
 baseline[arm.arm]={lr:arm.common_learning_rate,f1:mean(values),accuracy:mean(acc),f1_by_seed:values,scaled_floor:floor,f1_lower:floor/(33*2**36)}
}
let summaries=Object.fromEntries(Object.entries(hcsn).map(([rate,c])=>[rate,{f1:mean(c.map(y=>y.macro_f1)),oracle_f1_upper:mean(c.map(y=>y.macro_f1_upper)),accuracy:mean(c.map(y=>y.accuracy)),exchangeable_upper:mean(c.map(y=>y.exchangeable_upper)),oracle_accuracy_upper:mean(c.map(y=>y.accuracy_upper))}]));
let certificate=sum(Object.values(all).map(z=>z.max_exchangeable_scaled_floor))+33;
check(certificate<baseline.attention.scaled_floor&&certificate<baseline.gru.scaled_floor,'hard-output bound');
return {exchangeable_scaled_upper:certificate,common_scale:33*2**36,exchangeable_over_all:certificate/(33*2**36),accuracy_all:mean(Object.values(all).map(r=>r.maximum_accuracy_bound)),observations:curves.observations.length,all_fits:fit.size,basecurves,original_epochs,continuation_epochs,maxerr,all,selected:hcsn,summaries,baseline,oracle_over_all:mean(Object.values(all).map(r=>r.maximum_bound)),canonical_class_support:counts.filter(Boolean).length}
};
const gitOid=data=>{const num=data.length;const label='blob '+num+'\0',total=label.length+num;
 const wire=new Uint8Array((total+72)&~63);
 for(let k=0;k<label.length;k++)wire[k]=label.charCodeAt(k);
 wire.set(data,label.length);wire[total]=128;
 const dv=new DataView(wire.buffer);dv.setUint32(wire.length-4,total*8);
 const state=new Int32Array([0x67452301,0xefcdab89,0x98badcfe,0x10325476,0xc3d2e1f0]);
 const word=new Int32Array(80);
 for(let pos=0;pos<wire.length;pos+=64){
  for(let j=0;j<16;j++)word[j]=dv.getUint32(pos+4*j);
  for(let j=16;j<80;j++){let v=word[j-3]^word[j-8]^word[j-14]^word[j-16];word[j]=(v<<1)|(v>>>31)}
  let [a,b,c,d,e]=state;
  for(let j=0;j<80;j++){
   const term=j<20?((b&c)|((~b)&d))+0x5a827999:j<40?(b^c^d)+0x6ed9eba1:j<60?((b&c)|(c&d)|(b&d))+0x8f1bbcdc:(b^c^d)+0xca62c1d6;
   let z=(((a<<5)|(a>>>27))+term+e+word[j])|0;
   e=d;d=c;c=(b<<30)|(b>>>2);b=a;a=z;
  }
  state[0]+=a;state[1]+=b;state[2]+=c;state[3]+=d;state[4]+=e;
 }
 return Array.from(state,x=>(x>>>0).toString(16).padStart(8,"0")).join("")};
const groups=[[4821],[4836],[4889,4890],[4873],[4874],[4875],[4876],[4877],[4878],[4891],[4892],[4894],[7584,7585,7586,7587,7588,7589,7590,7591,7592],[4729,4730,4731,4732,4733,4734,4735,4736,4737,4738,4739,4740,4741,4742,4743],[4744,4745,4746,4747],[4809],[4810],[4811],[4812],[4815],[4818],[4824],[4834],[4835],[4846],[4847]];
const selected={"4729":[5,10,17,20,25,29,33,38,42],"4744":[12],"4809":[5],"4810":[5],"4811":[3],"4812":[2],"4815":[1,46,47,90],"4818":[3,4],"4821":[0,1,9,18,19,27],"4824":[0],"4834":[3],"4835":[21,24],"4836":[5,9,13,19,25,27],"4846":[0,2,3],"4847":[1,10],"4873":[1,2],"4874":[4,5],"4875":[2,4],"4876":[4],"4877":[6,7],"4878":[2],"4889":[0,2],"4891":[30,31,35,39,43,47,51,55,59,63,67,71,75],"4892":[2],"4894":[6],"7584":[4]};
const refs=[["P4821","9bc6bd3fc7115818082b3d88f7260dbba04c84fe",449039,"0fbda8a006c48e5a04f14a31e10a675cfeea37c872ed69bba9bc314bf1523036"],["P4836","da267e2e187e9c0b142438d9d2c8768f58a54cc4",303340,"b5d04325ff9e078f8a638739cdb3bd45562766fa09d1ebeda877ece095b1dde1"],["P4889","65d791ffa845fd9921c0f67b62d0addcf5088906",500000,"f0cefc646332f6b3531a5f2a314d0c73e27cd4ecc410c7d3855eb7833903ee06"],["P4890","afb3957136782ef194185282bc486e8acba427f6",466326,"49bcbb3df13704f8c4dabcb8a4351c488640e81a6f0c1e4dcb6972d067373e0a"],["P4873","f59249e1e86197af0d779203a8b985b047442c48",220276,"d66acbff145ef8139f50183506bb68573aeb14fc16bfd7a7662d4f38f7002fdb"],["P4874","f95a63a93cf45dfe1a02c402b93c91fa5275c1fe",15938,"1dc94fef917f0797bca265cbaf893dc3196ec4f3415ea4bc6eb05fbe5a2d18cf"],["P4875","00383f70e7c125ac1071d75e507b964a1edfde20",20398,"d0ac24299be85328d6e5bb64bc1826d02374a0db1fe500ca8c90d14da084c122"],["P4876","f295f9ba53c5e4589dc1df44582986cc2e41342d",30515,"84b2593080b812e496ffb6481216ff3b45c019b7dd8c773d083cd74b7ca208c9"],["P4877","e55f1632d8127b09dc70b663e5a67fd176bf699c",71561,"3624de562dd569e525e7433fa1eb0ff21f0571d953564aaca318b2c3e1a38cd4"],["P4878","e32b99952cb489cb903454551a5940b23e614a9b",7916,"c0985ddaa1a6b4f03329ae5abca18ce506da5f89980be4ad5d264e84870a1069"],["P4891","79458e91f5e03fc293efa96f10dadb62f8c5790c",257038,"82f0d43ec6921e0a2b4bb42180d37000f400e13657186264679c382ca393f04d"],["P4892","0cae46becd02f8899ddddafad2063170b7b102f1",10647,"e1d29e74beaa106fc90e5474ba0f4844be59b7408fd4f7700ba8b61cd5ea6a44"],["P4894","f6b42de6db5d8dae7e42a88c4b07c2bb4c1b44bf",77859,"cab12a2f8f73660e3436e68c2dc84f072f1be857dc5513e8f956c995f2e7d743"],["P7584","6546dddfade76894f2002dbd408225bea372d1e8",65536,"c9475dd9804044256dfd975e82bcf688e4d6a9973b66527f35ec4f4c57474ec6"],["P7585","9f3e1526a0c20c25bb4a113630bcb29cba5a6361",65536,"0d9e7758404a48797009039cbcf162aec71a0155ee82721c52585c925c9e54a2"],["P7586","3c2d32c7c7de3f10915fb7b8038b295e044f7f4e",65536,"0a45e81e55d7c8d38e6e4aead148e9b969568e0f83bf2f5f30f5d74ae5a3c14e"],["P7587","40d2bbc21b51fd19d9a3d548915437f03b3a890e",65536,"4b7daf5d91963c7aa5e7ccf19ae4f9ded98c93d1e362d786168a763a6a5a27b3"],["P7588","e2920feece3d2909f4ab10ad12535ec7b8545e72",65536,"175945fb31d049663e7693ecdaed8d077275424dfacb75e687225eb3a58865fb"],["P7589","c442ad51f7d87afcc769a7f2f60c9d733a0f8f32",65536,"eddceaf9877de9a10866d12f242440f5cec0f8554e4bb117453b63d45a7d3cea"],["P7590","b068a40884505ab868b8c7fd64bf12635ce89e74",65536,"52b9528eca2cc975e042768ce12dea0ac518f78528c74f38396cda0c23a5f082"],["P7591","54229890a5faf9cf7397e46f5c7c2b686f3ffa89",65536,"0e5cbe62e88f373d18fc3aa6ccc0e4ca78a0cbb96529d70474504fb233ecc9c4"],["P7592","d93d1cae83bfe62af9f30d7ab76f17ca3e160d73",61204,"845140e5b493e6bfe018ec05b49a7ef5a25df000001258607a926655e72ee554"],["P4729","389e1ef7e4b7b2c820c6e537dff0c614b5321e40",200000,"cc1f2d849ba66aefe653cc41ea52f95a91bf97c927745b1bfef3fca251b03c2d"],["P4730","4c0b69b0f73cc33896942e4dc7d0e634c73dccf2",200000,"5e2841210779cb02b834f4445b73074b2646a9c3eb338d39f0361ffb05b246e6"],["P4731","b2fe66488ca6e09a9be0160579f0516f78abcfd7",200000,"bd68f3048a40c8465dae83f8f4915f0fb1e60591681812048b85210e971a50e5"],["P4732","b45af84b1296731339efafc7d510461c66c33b44",200000,"a21bdddc36d646a821eaa9fc97d723e43cff8a871c306b5800226b7a03aec694"],["P4733","90c93be4d332a504c99a9dea2c68c47d3606f494",200000,"ff8ad5662223611d02fc59b6b16f3af6af038f4706707de052519de79235aadb"],["P4734","a49632597c37a2ff059ac5d46a3eb962f3d94f95",200000,"d786e225fed93c3484523581197b31f29cb67c7416c438b4ffba0db9501feec0"],["P4735","58a7aed19ec8647a7728aff97d68d72ee273917d",200000,"0a4be11bb5dadc0fbeef07aad65a004f537b81f406a84043a84f56ea9c56fd35"],["P4736","c5db5e304a5ff2b43a52c5b42afb2153c45b5cb0",200000,"d7b0040a68fc304640b2cd340195802add6735998654a8a3319574586b9de22e"],["P4737","294216ebcec1e56fcd763b741181778837c2aed1",200000,"d6b65dc31e4bb4c25054d988ab58e25b86c74a38b2a9e33405f50a5446bbefb3"],["P4738","38cabec3e245e7b8abc11ba1dd61eeec1e41b853",200000,"82a35ab12257d952c822abd964de6e9a52141cfc56cbcbd2375f4e3d2117f40c"],["P4739","909cea93fb4c3f9fbb5b0856d79a5b3ddb8a3875",200000,"120803468c5dcf77ee111bdad352dbcaac7a6a07f181604f7d7238f77f50b958"],["P4740","57b2df1d061dd60a6239cf18ad5b2438a74626d4",200000,"0657559f1d9c2d9ab9085b08b6d4b174eaca7a116802410e08f14db5b7e8f78a"],["P4741","2d19b85296c9cdee51e5953ac073933b56b6f25a",200000,"52b60595717ffcd9bcf6cb3b36b0cd845f6f0d2d1026f1fe4f94a746def8b131"],["P4742","3607d380b17f0d615a5b3eee2cc2866da404e75c",200000,"7a0ee26be69321eb861e842a2cd1e414b32f4d578148a49f8012c0052697f8fa"],["P4743","3f04f2d16e841792fcf960adaf08e871ea74eac9",160740,"91f343710eb1902fa2b4ac4a5ca1bfd4fe201e2f08657dc1cb8cb28cacdbb29a"],["P4744","3a68873bed82ec22e4026c0036954c2b3ce817c7",524288,"edc0ae228ec70873504f3b5d04f4eb489ec5aff3e0c0f9a668c59202570a1aa7"],["P4745","22763b83c4e95bea1b1aa422ef8372f8e7802456",524288,"0571e7b443b2df25913d976d2711fb7c0abddc941852d4c05d13762c2e485f4f"],["P4746","3ce7253c93e8355f3aefa834f348d8760695c3b3",524288,"e15b9b6e8d93af95bd628b4c76fd52df1a6800f6ee1c6d0d67cf1187862815dc"],["P4747","76b98394c5542b0db9fa11c3e431392f376e0b38",69205,"1fbdc7a4093d2c98ddc1f21d63131c701b311b926b49a58e1ab244920a4284da"],["P4809","7ec5c819c23468e72ffb14690d9360afacb187cd",278414,"23fbe126fb13dc2aee5731919f174b0974abbb237d4e15c201cbf14c6cf05dbe"],["P4810","b9d332be7441ca76f1f03291927db2c28c60be91",269574,"cea3eb1509ecec51174b0c86b0f60b5ed4eb938d0739972bcaa6c46f94fb5e96"],["P4811","de311676a2194e9079fbd0a40611e46e4a5ca9fc",16358,"41d803c9609f1a8ce4867de0ce185745d655481fd078b53ab39212adcbfdff8a"],["P4812","cadf3cce2e6cd774ce8f246ce0ed457083c68023",11641,"8c52fa6738612435a07b34f7d0a936dce66c9e71b5dca41e0dbb49ce9176063e"],["P4815","ed999fe0b3796c862b2d629a1c76ed7ec83781a0",305937,"0cd5d6c99e7c5ccf7d86b8a80f091ed87a435d7408dca9f13bca2b2c115a94d9"],["P4818","64f11edb4a6b5a28c1987a02601e30f0de345c25",28196,"95d3423608af50043e842355f12f67f38095f62a5d0ef56c63835ab463ab3b13"],["P4824","007ed261989ea1a627d33f0a1500a54354d76196",433053,"8688571586b22efe9424ccf04d2fa4abcf88fe9e4f1621fb9ef19ca0cdcde443"],["P4834","682314a4029553e8119b847c6838bbd947635eae",15018,"ac2c8cf0557f9834d09bb5a313270705c5dcb0a4226482b65a65e7234563ce7b"],["P4835","48a20dd081f92d8be0024c521a4c6b8693015951",121382,"039dc18d0cec08135a6ba3108fe25b4493eaca61e0d0340081895ec93a97fbaf"],["P4846","b2b7c83210dfe26eddbaeea89bb258898dc0fc5e",71676,"43c1529d054a89b9ad353cc429c326624bae8e707ff8e66bb1e12052d9797b0b"],["P4847","7e7c0bab96fb3ac027f98d3006e3a236fbf7c168",69840,"d77bfc75b3357d444c4e60a061b619c89df19dbb6bdae4caacc81c971a9198b9"]];
const out={tip:"010069a9574a328c8358e9f1c72dca55289f9641",refs,archives:{},selected_records:0,header_count:0,selected_bytes:0,has_admission_hold:0,verified_payload_bytes:0};
const check=(ok,m)=>{if(!ok)throw Error(m)};
const equal=(a,b)=>a.length===b.length&&a.every((v,j)=>v===b[j]);
function join(parts){
 let v=new Uint8Array(parts.reduce((a,z)=>a+z.length,0)),p=0;
 for(let x of parts){v.set(x,p);p+=x.length}
 return v
}
let keep={},hashes=new Map(),states=[];
for(let group of [...groups].sort((a,b)=>Number(a[0]===4744)-Number(b[0]===4744))){
 let n=group[0],parts=[];
 for(let i of group){
  let [,b,L,h]=refs.find(z=>z[0]==='P'+i),raw=await readGit(b);
  check(raw.length===L&&h===digest(raw)&&gitOid(raw)===b,"identity");parts.push(raw)
 }
 let bytes=join(parts);let {items,extract}=archive(bytes,codec);
 let a=out.archives[n]={members:items.length,parts:group.length,sha256:digest(bytes),bytes:bytes.length,verified_json:0,verified_numeric:0,selected_indices:selected[n]};
 out.header_count+=items.length;
 let read=i=>{let buf=extract(items[i]);out.verified_payload_bytes+=buf.length;return buf};
 for(let j of selected[n]){
  check(/\.json$/i.test(items[j].path),"type");
  let raw=read(j),hash=digest(raw),tag=n+"-"+j;
  if(!hashes.has(hash))hashes.set(hash,[]);
  hashes.get(hash).push(tag);
  let s="";for(let k=0;k<raw.length;k+=12000)s+=String.fromCharCode(...raw.subarray(k,k+12000));
  let row=JSON.parse(decodeURIComponent(escape(s)));
  check(row&&typeof row==="object","json");
  if(row.scientific_admission==="HOLD")out.has_admission_hold++;
  if(["4873-2","4889-0","4891-30","7584-4","4729-5","4744-12","4821-1","4821-9","4821-19","4821-27"].includes(tag))keep[tag]=row;
  out.selected_records++;a.verified_json++;out.selected_bytes+=raw.length;
 }
 let number=i=>{check(/\.(bin|f64le)$/i.test(items[i].path),"numeric");a.verified_numeric++;return read(i)};
 if(n===4729){
  for(let [cap,pairs]of [[18,[[19,23]]],[27,[[28,32],[8,13]]],[36,[[37,41],[9,14]]]]){
   let packet=number(cap),x=reconstruct(packet,digest),packed_git=gitOid(packet);
   for(let [i,j]of pairs){
    let u=number(i),v=number(j);check(equal(x.buf,u)&&equal(u,v),"oracle");
   }
   states.push({...x,packed_git});
  }
  check(gitOid(number(6))===states[1].packed_git&&gitOid(number(7))===states[2].packed_git,"coarse");
  check(states[2].packed_git==="046da95c540656c7700c1a178f15caf7fabb9789","third cycle ingress")
 }
 if(n===4744){
  for(let i=0;i<3;i++)check(gitOid(number(7+i))===states[i].packed_git,"warm");
  let stack=join(states.map(x=>x.buf)),r=keep["4744-12"],c=keep["4729-5"];
  check(equal(stack,number(6))&&equal(stack,number(11)),"full");
  let hash=digest(stack),count=stack.length/8,coarse=count+states[1].buf.length/8+states[2].buf.length/8;
  check(count===r.comparison.coordinates&&hash===r.comparison.candidate_sha256&&hash===r.comparison.oracle_sha256&&c.coordinate_comparisons===coarse,"reported");
  check(!r.qualification&&!r.all_closed&&!c.qualification&&!c.all_closed,"scope");
  out.n128={cuts:states.map(v=>({...v.summary,packed_git:v.packed_git})),dense_coordinates:count,coarse_and_cold:coarse,sha256:hash,imported_qualification:false}
 }
}
out.duplicate_records=[...hashes.values()].filter(v=>v.length>1);
out.unique_records=hashes.size;
out.curves=compare(keep["4889-0"],keep["4891-30"],keep["4873-2"]);
out.plif=[19,27,1,9].map(i=>{
 let v=keep["4821-"+i];
 check(v.formal_fits_started===0&&v.common_weights_unchanged&&v.scientific_admission==='HOLD',"diagnostic");
 return {index:i,updates:v.updates,passes:v.passed,prefix_abs:v.causal_prefix_max_abs_error,checkpoint_abs:v.fresh_checkpoint_forward_max_abs_error}
});
let regen=keep["7584-4"];
check(regen.arm==="regenerative_dual"&&!regen.formal_fit_budget_guaranteed&&regen.formal_training_fits===0,"regenerative");
out.regenerative_dual_expected_parameter_count=regen.expected_parameter_count;
return out
};
export function advance(ordered,previous,refs,shaText){
 if(ordered.length!==44762||new Set(ordered).size!==44762||ordered.some((o,k)=>!/^[a-f0-9]{40}$/.test(o)||k>0&&o<=ordered[k-1]))throw Error("ledger");
 function collect(bits){
  let keep=[],left=[];
  for(let i=0;i<ordered.length;i++)(bits&(1n<<BigInt(i))?left:keep).push(ordered[i]);
  return {covered:keep.length,remaining:left.length,covered_ids_sha256:shaText(JSON.stringify(keep)),remaining_ids_sha256:shaText(JSON.stringify(left)),remaining_zero_based_ledger_hex:bits.toString(16)}
 }
 let mask=BigInt("0x"+previous.remaining_zero_based_ledger_hex),before=collect(mask);
 if(previous.covered!==41714||before.remaining_ids_sha256!==previous.remaining_ids_sha256||before.covered_ids_sha256!==previous.covered_ids_sha256||before.covered!==previous.covered)throw Error("predecessor");
 for(let [,oid]of refs){
  let k=ordered.indexOf(oid);if(k<0||!(mask&(1n<<BigInt(k))))throw Error("not new");
  mask^=1n<<BigInt(k);
 }
 return {prior:before.covered,added:refs.length,...collect(mask)}
}

