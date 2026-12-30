// Historical synthetic observations and aggregate verification. No execution of old binaries.
export const analyse=async (readGit,digest)=>{
const refs=[["P10474","45e637636457c9f684452c08157fa5f70ba1922d",21920,"055975fedfcee3502d077741818dd25a053164318e974e375173b01702e7fd6b","a35a68359871462c6526982ac76f621de8af5f38"],["P10571","d247aa92b9bb361bb4a734e022fcb97d565945db",12672,"ba1ab4973dec778c8e2f114facba656ad2c070249d195b865fb21c61d0b6b5ce","a35a68359871462c6526982ac76f621de8af5f38"],["P10488","61cfc711218f4cfe46ae2e25a3b64a890109d31c",26048,"0c0b1be64902486c586c63a8bc2b94fe39e025698d0539848f6cdd68ab19d0e0","4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0"],["P10531","994e31edec9104a57dfa3c29705531d00f5b4680",13736,"15d1b97bc7adc7130ccf23069544a500a2bcd6894083ac5fcc0183c78d5ebcda","4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0"],["P10492","64925adf47cd65f4869a19e1aa856c9664adce1b",312624,"a96fbe8ee36be2fdaa2a5894462f415f9724acf199ae31745c471092c26f6615","76f6e91285ff25926eda2c7bf57f70e99431c6ec"],["P5191","1c6cb3142e3f1af3c082f722b66290cba64b41b2",253491,"d413598124529a2756fe012e7cadcea81af0dcf07d1a3144eebb8c5a3c9c35f8","04968cc615f6a8c86e3ce501bb37bf53e34e0823"],["P5192","62a9a12bc2ac2b4c735b3d7919dd7534765f7ff6",159522,"d9ad699fc921ff475d3386757039b81e9c44de8b8668336b6b6ea1d26cdaf399","04968cc615f6a8c86e3ce501bb37bf53e34e0823"],["P5193","47def5061df60bf20ce32ac85fb797de550c4a12",243542,"82b95bec34bf25dd03ff695ad417d69ae18de6edf73f8af03ec4b93748632dfc","04968cc615f6a8c86e3ce501bb37bf53e34e0823"],["P9788","3243dfddb9a6522ac1a58738102963a7c2c9d5c6",1019508,"f6a4e4d473feef5ad0103cf0816b650060429d5ea4ba8a67d2430fdd01b84ef2","452bdc162b5f4543e9b4c0204a658b54456eb142"],["P10120","da09a5f73126922e8a169f0dc6f0becb7f853845",1071123,"35348a015de633db34f4d347095a8390ee37421f680863a08f3ec0a6ef043093","76f6e91285ff25926eda2c7bf57f70e99431c6ec"]];
const elf=(u,digest)=>{
const ck=(b,m)=>{if(!b)throw Error(m)};
ck(u[0]===127&&u[1]===69&&u[2]===76&&u[3]===70&&u[4]===2&&u[5]===1,"header");
const v=new DataView(u.buffer,u.byteOffset,u.byteLength),w=i=>v.getUint16(i,true),d=i=>v.getUint32(i,true),q=i=>Number(v.getBigUint64(i,true));
let n=w(60),p=q(40);ck(n<256&&w(58)===64&&w(52)===64&&p+n*64<=u.length,"sections");
function section(j){
 let i=p+64*j,a=q(i+24),L=q(i+32),kind=d(i+4);
 ck(kind===8||a+L<=u.length,"bounds");
 return {kind,name:d(i),bytes:kind===8?null:u.subarray(a,a+L)}
}
const names=section(w(62)).bytes;let text;
for(let j=0;j<n;j++){
 let s=section(j),stop=names.indexOf(0,s.name);ck(stop>=s.name&&stop-s.name<200,"name");
 let key=String.fromCharCode(...names.subarray(s.name,stop));
 if(key===".text"){ck(s.bytes&&s.bytes.length>0,"nonempty");text=s.bytes}
}
ck(!!text,"text");return {machine:w(18),type:w(16),sections:n,code_length:text.length,code_sha256:digest(text)}
},zip=(buf,codec)=>{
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
},codec=(()=>{
const ck=(ok)=>{if(!ok)throw Error('compressed data validation')};
const crc=new Uint32Array(256);
for(let a=0;a<256;a++){let x=a;for(let i=0;i<8;i++)x=(x>>>1)^((x&1)?0xedb88320:0);crc[a]=x}
function crc32(arr){let h=-1;for(let i=0;i<arr.length;i++)h=(h>>>8)^crc[(h^arr[i])&255];return (~h)>>>0}
function inflate(buf,size,checksum,max=8<<20){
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
const progress=d=>{
const rows=d.per_contract,mean=x=>x.reduce((s,t)=>s+t,0)/x.length,C=(x,m)=>{if(!x)throw Error(m)};
let n=rows.length,se=x=>Math.sqrt(mean(x.map(v=>(v-mean(x))**2))/(x.length-1));
let paired=0,groups={},metricError=0,all=[];
for(let key of Object.keys(rows[0].comparison)){
 let [x,y]=key.split('-minus-'),sets=[];
 for(let v of rows){
  let z=v.comparison[key].fit_cluster,t=z.values;
  C(t.length===5&&t.every(Number.isFinite),"seeds");paired+=t.length;
  metricError=Math.max(metricError,Math.abs(mean(t)-z.mean),Math.abs(se(t)-z.se),Math.abs(mean(t)-(v.metrics[x].utility-v.metrics[y].utility)));
  sets.push(t)
 }
 let diffs=sets.map(y=>mean(y)),v=sets.map(y=>se(y)**2),s=v.reduce((a,b)=>a+b),mean_delta=mean(diffs),SE=Math.sqrt(s)/n,df=s?s*s/v.map(x=>x*x/4).reduce((a,b)=>a+b):null;
 let ordered=sets.map(z=>[...z].sort((a,b)=>a-b));
 let upper=se(Array.from({length:5},(_,j)=>mean(ordered.map(row=>row[j]))));
 groups[key]={mean_delta,SE,df,upper,positive:sets.flat().filter(t=>t>0).length,zero:sets.flat().filter(t=>t===0).length};
 if(d.aggregates[key]){
  let a=d.aggregates[key].fit_cluster;
  C(Math.abs(mean_delta-a.mean)<1e-10&&Math.abs(SE-a.standard_error)<1e-10&&Math.abs(df-a.degrees_of_freedom)<1e-10,"aggregate")
 }
 all.push(sets)
}
C(n===8&&metricError<1e-12,"reports");
let left=rows.flatMap(v=>v.comparison["direct_hard_analytic-minus-fixed_analytic"].fit_cluster.values);
let right=rows.flatMap(v=>v.comparison["qvi_analytic-minus-fixed_analytic"].fit_cluster.values);
return {n,paired,metricError,groups,identical_contrasts:left.every((x,i)=>x===right[i]),upstream_pairs:d.same_policy_ordinary_analytic_pairs,upstream_nulls:d.all_physical_nulls_equal}
};
const tar=b=>{
let n=0,files=[],check=x=>{if(!x)throw Error("tar")};
for(let i=0;i<b.length;){
 let h=b.subarray(i,i+512);
 if(h.every(x=>x===0)){check(i+1024<=b.length&&b.subarray(i).every(x=>x===0));break}
 check(h.length===512);
 let path=String.fromCharCode(...h.subarray(0,100)).split("\0")[0],size=parseInt(String.fromCharCode(...h.subarray(124,136)),8);
 let sum=0;for(let j=0;j<512;j++)sum+=j>=148&&j<156?32:h[j];
 check(sum===parseInt(String.fromCharCode(...h.subarray(148,156)),8)&&size>=0&&size<=1<<20&&i+512+size<=b.length);
 if(/\/(?:continuous_diagonal_ssm|gru|hx_distribution)\.json$/.test(path)){
  let u=b.subarray(i+512,i+512+size),s="";for(let k=0;k<u.length;k+=8192)s+=String.fromCharCode(...u.subarray(k,k+8192));
  let x=JSON.parse(decodeURIComponent(escape(s)));files.push(x)
 }
 i+=512+512*Math.ceil(size/512);n++
}
check(n===228&&files.length===24);return files
};
const study=items=>{
const check=(x,m)=>{if(!x)throw Error(m)},sum=x=>x.reduce((v,y)=>v+y,0),avg=x=>sum(x)/x.length;
const A=[[16,4,12,3,11,4],[4,16,3,12,4,11]];
const softmax=x=>{let z=x.map(t=>Math.exp(t-Math.max(...x)));return z.map(t=>t/sum(z))};
const H=x=>-x*Math.log(x)-(1-x)*Math.log(1-x);
const evalBit=(a,b,quant=false)=>{
 let ce=0,brier=0,hits=0;
 for(let i=0;i<6;i++){
  let u=A[0][i]/100,v=A[1][i]/100,p=b[i]/(a[i]+b[i]);if(quant)p=Math.round(p*2**24)/2**24;
  ce-=u*Math.log1p(-p)+v*Math.log(p);
  brier+=u*p*p+v*(1-p)**2;
  hits+=p>=.5?v:u
 }
 return {ce,brier,hits}
}
let types={continuous_diagonal_ssm:1052,gru:1636,hx_distribution:15},rows=Object.fromEntries(Object.keys(types).map(k=>[k,[]]));
let numeric=0,weights=0,checks=0;
for(let trial of items){
 let k=trial.kind,n=types[k];
 check(n&&trial.status==='completed'&&trial.inference_uses_teacher===false&&trial.budget_cpu_seconds===20,"entry");
 for(let m of [trial.selected_model,trial.final_model]){
  let values=Object.values(m.parameters).flat(Infinity);
  check(n===m.parameter_count&&n===values.length&&values.every(Number.isFinite),"parameters");
  weights++;numeric+=n
 }
 let points=trial.history,chosen=points.reduce((r,v)=>v.validation_joint_ce<r.validation_joint_ce?v:r);checks+=points.length;
 check(chosen.updates===trial.selected_update&&Math.abs(chosen.validation_joint_ce-trial.selected_validation_joint_ce)<1e-12,"selection");
 check(points.every((v,j)=>Number.isFinite(v.validation_joint_ce)&&v.updates<=trial.updates&&(!j||v.updates>points[j-1].updates)),"ordering");
 let now={seed:trial.seed,steps:trial.updates,validation:chosen.validation_joint_ce,cpu:trial.total_fit_cpu_seconds};
 if(k==="hx_distribution"){
  let [a,b]=trial.selected_model.parameters.emission_logits.map(softmax);
  check(a.length===6&&b.length===6,"emissions");now.channel=evalBit(a,b);
 }
 rows[k].push(now)
}
for(let r of Object.values(rows)){r.sort((a,b)=>a.seed-b.seed);check(r.length===8&&new Set(r.map(y=>y.seed)).size===8,"pairs")}
for(let j=0;j<8;j++){
 let a=rows.hx_distribution[j],b=rows.continuous_diagonal_ssm[j],c=rows.gru[j];
 check(a.seed===b.seed&&a.seed===c.seed&&a.validation<b.validation&&b.validation<c.validation,"selected ranking")
}
let direct=evalBit(...A),rounded=evalBit(...A,true),base=H(.5);
let local=rows.hx_distribution.map(t=>t.channel);
let selected={ce:avg(local.map(t=>t.ce)),hits:avg(local.map(t=>t.hits)),brier:avg(local.map(t=>t.brier)),
 wins:local.filter(t=>t.ce>direct.ce).length};
let stats={};for(let [k,list]of Object.entries(rows)){
 stats[k]={parameters:types[k],seeds:list.length,mean_steps:avg(list.map(x=>x.steps)),mean_cpu:avg(list.map(x=>x.cpu)),mean_validation:avg(list.map(x=>x.validation))}
}
return {weights,numeric,checks,stats,base,direct,rounded,selected,delta_ce:selected.ce-direct.ce,delta_brier:selected.brier-direct.brier}
};
const interpret=(source,nIn,nOut)=>{
 let lines=source.split("\n"),ops=[],regs=new Map(),max=(1n<<64n)-1n;
 let ck=(v,m)=>{if(!v)throw Error(m)};
 let ok=(r,t)=>{ck(regs.get(r)===t,"type")};
 ck(lines.at(-2)==="end","end");
 for(let line of lines.slice(3,-3)){
   let m=line.match(/^  (y\d+|_)(?::(u32|u64|usize|bool))? = ([a-z0-9.]+)\(([^)]*)\)(?: \{"value":(\d+)\})?$/);
   ck(m,"grammar");
   let [,dest,kind,op,params,val]=m,[a,b,c]=params.split(","),effect;
   if(op==="const"){
      let x=BigInt(val);ck(x>=0n&&x<=max&&kind!=="bool","constant");effect=()=>x
   }else if(op==="buffer.load.u64.le"){
     ck(a==="data"&&kind==="u64","load");ok(b,"usize");effect=(r,i)=>{let p=Number(r[b])/8;ck(i[p]!==undefined,"offset");return i[p]}
   }else if(op==="buffer.store.u64.le"){
     ck(a==="out"&&dest==="_","out");ok(b,"usize");ok(c,"u64");effect=(r,i,o)=>{let p=Number(r[b])/8;ck(Number.isInteger(p)&&p>=0&&p<nOut&&o[p]===undefined,"slot");o[p]=r[c]}
   }else if(op==="select"){
     ok(a,"bool");ok(b,"u64");ok(c,"u64");ck(kind==="u64","select");effect=r=>r[a]?r[b]:r[c]
   }else if(op==="bool.and"){
     ok(a,"bool");ok(b,"bool");ck(kind==="bool","bool");effect=r=>r[a]&&r[b]
   }else{
     ok(a,"u64");ok(b,"u64");ck(kind===(op.startsWith("compare.")?"bool":"u64"),"output");
     effect=({"compare.ge":r=>r[a]>=r[b],"compare.eq":r=>r[a]===r[b],"int.add.checked":r=>r[a]+r[b],"int.sub.checked":r=>r[a]-r[b],"int.mul.checked":r=>r[a]*r[b],"int.div.checked":r=>r[a]/r[b],"int.rem.checked":r=>r[a]%r[b]})[op];
     ck(effect,"unknown")
   }
   ck(dest==="_"||!regs.has(dest),"SSA");if(dest!=="_")regs.set(dest,kind);
   ops.push([dest,effect])
 }
 let end=lines.at(-3).match(/^  ret\((y\d+)\)$/)?.[1];ok(end,"u32");
 let r=Object.create(null);
 return raw=>{
   ck(raw.length===nIn,"inputs");let args=raw.map(BigInt),out=Array(nOut);
   for(let [dest,f]of ops){let x=f(r,args,out);if(dest!=="_"){ck(typeof x==="boolean"||typeof x==="bigint"&&x>=0n&&x<=max,"overflow");r[dest]=x}}
   ck(r[end]===0n&&Array.from(out).every(v=>v!==undefined),"not written");return out
 }
};
const kernel=interpret(emitObservation(),21,21),carry=interpret(emitProduct(),6,7);
const cases=(digest)=>{
const Q=2**24,check=(ok,m)=>{if(!ok)throw Error(m)};
let seed=13201603,rows=[];
for(let i=0;i<20;i++){let p=Array(20).fill(0);p[i]=Q;rows.push(p)}
for(let i=0;i<20;i++)for(let j=0;j<i;j++)for(let k of [1,Math.floor(Q/2),Q-1]){let p=Array(20).fill(0);p[i]=k;p[j]=Q-k;rows.push(p)}
for(let i=0;i<2048;i++){
 let cut=[0,Q];for(let j=0;j<19;j++){seed=(1664525*seed+1013904223)>>>0;cut.push(Math.floor(seed/256))}
 cut.sort((a,b)=>a-b);rows.push(cut.slice(1).map((x,i)=>x-cut[i]))
}
const invalid=Array(20).fill(0);let output=new Uint8Array((rows.length*8+5)*336),view=new DataView(output.buffer),offset=0;
let rejected=0,calls=0,max_j=0,max_tv=0,max_bit=0,max_alternating=0;
function write(w){view.setBigUint64(offset,BigInt(w),true);offset+=8}
function checkOne(token,p){
 let w=p.map((v,j)=>token===7?v:token===6?(j>=16?v:0):j>=16||token>7?0:v*[[16,4],[4,16],[12,3],[3,12],[11,4],[4,11]][token][j%2]);
 let total=w.reduce((x,y)=>x+y);let bad=token>7||total===0||p.reduce((x,y)=>x+y)!==Q||p.some(x=>x>Q);
 let running=0,prior=0,S=0,err=0;
 write(token);p.forEach(write);
 let vals=[];
 for(let k=0;k<20;k++){
  let i=2*(k%10)+Number(k<10);
  let old=prior;running+=w[i];
  prior=bad?0:Number((2n*BigInt(Q)*BigInt(running)+BigInt(total))/(2n*BigInt(total)));
  let y=prior-old;
  check(y>=0&&y<=Q,"range");
  if(!bad){
   let d=Math.abs(y*total-Q*w[i]);
   check(d<=total&&(!w[i]?y===0:true)&&(token!==7||y===p[i]),"bound");
   max_j=Math.max(max_j,d/total);err+=d;
  }
  S+=y;vals[i]=y
 }
 let compiled=kernel([token,...p]);
 check([...vals,Number(bad)].every((v,i)=>compiled[i]===BigInt(v)),"kernel");
 vals.forEach(write);
 check(S===(bad?0:Q),"mass");
 if(!bad){
  let r=vals.reduce((s,v,i)=>s+v*(i%2),0),target=Q*w.reduce((s,v,i)=>s+v*(i%2),0);
  let e=Math.abs(r*total-target);check(2*e<=total,"bit bound");max_bit=Math.max(max_bit,e/total);
  let before=0,s=0,k=0;for(let [i,mass]of w.entries()){s+=mass;let a=Number((2n*BigInt(Q)*BigInt(s)+BigInt(total))/(2n*BigInt(total)));k+=(i%2)*(a-before);before=a}
  max_alternating=Math.max(max_alternating,Math.abs(k*total-target)/total);
 }
 if(!bad)max_tv=Math.max(max_tv,err/(2*total));
 write(Number(bad));calls++;rejected+=Number(bad);
}
for(let p of rows)for(let token=0;token<8;token++)checkOne(token,p);
checkOne(8,rows[0]);checkOne(6,invalid);checkOne(7,invalid);checkOne(0,[Q+1,...invalid.slice(1)]);checkOne(0,[Q-1,...invalid.slice(1)]);
check(offset===output.length,"counts");
return {digest:digest(output),rejected,calls,max_component_q24:max_j,max_tv_q24:max_tv,max_bit,max_alternating}
};
const check=(b,m)=>{if(!b)throw Error(m)};
let r={refs,elf:{},times:[],clock_items:0};
for(let [id,oid,n,h]of refs){
 let buf=await readGit(oid);check(buf.length===n&&digest(buf)===h,"identity");
 if(buf[0]===127){r.elf[id]=elf(buf,digest);continue}
 if(id==="P9788"){
  let u=codec.gz(buf),txt="";for(let j=0;j<u.length;j+=12000)txt+=String.fromCharCode(...u.subarray(j,j+12000));
  r.progress=progress(JSON.parse(decodeURIComponent(escape(txt))));continue
 }
 if(id==="P10120"){r.experiment=study(tar(codec.gz(buf)));continue}
 let arch=zip(buf,codec);
 for(let x of arch.items.filter(v=>v.path.endsWith(".npz"))){
  let npz=zip(arch.extract(x),codec),raw=npz.extract("dt.npy");
  check(String.fromCharCode(...raw.subarray(1,6))==="NUMPY"&&raw[6]===1&&raw[7]===0,"NPY");
  let m=new DataView(raw.buffer,raw.byteOffset,raw.byteLength),start=10+m.getUint16(8,true);
  let hdr=String.fromCharCode(...raw.subarray(10,start));
  let rows=Number(hdr.match(/'shape': \((\d+), 6\)/)?.[1]);
  check(hdr.includes("'fortran_order': False")&&hdr.includes("'descr': '<f8'")&&rows>0&&start+48*rows===raw.length,"structure");
  for(let i=start;i<raw.length;i+=8){check(m.getFloat64(i,true)===.48,"time");r.clock_items++}
  r.times.push({id,headers:npz.items.length,length:rows,ticks:6,dt:.48})
 }
}
check(Object.keys(r.elf).length===5&&r.clock_items===384,"completeness");
r.integer_cases=cases(digest);
const Q=2**24;
let p=1,u=1,v=Q-1;
for(let i=0;i<15;i++){
 let a=i===0?4:1,b=i===0?1:4;
 u*=b;v*=a;let num=p*b,den=p*b+(Q-p)*a;p=Math.floor((2*Q*num+den)/(2*den))
}
check(p===0&&u>v,"underflow witness");
r.stalled={steps:15,exact_numerator:u,exact_denominator:u+v,mass_q24:p};
const product=(digest)=>{
 const Q=1n<<24n,B=1n<<60n,mult=[[4n,1n],[1n,4n],[4n,1n],[1n,4n],[11n,4n],[4n,11n]];
 let raw=new Uint8Array(104*17000),dv=new DataView(raw.buffer),off=0;
 let signatures=0,calls=0,bad=0,carry_flips=0;
 function invoke(t,n,l,r){
  let row=[BigInt(t),BigInt(n),l/B,l%B,r/B,r%B];
  let ok=t<6&&n<27&&l<B*B&&r<B*B&&(n>0?l+r>0n:l+r===Q);
  let [a,b]=mult[t]||[0n,0n],u=l*a,v=r*b;
  ok=ok&&u<B*B&&v<B*B;
  let values=ok?[BigInt(n+1),u/B,u%B,v/B,v%B,BigInt(v>=u),0n]:[0n,0n,0n,0n,0n,0n,1n];
  let compiled=carry(row);
  if(!values.every((x,j)=>compiled[j]===x))throw Error("product mismatch");
  for(let w of [...row,...values]){dv.setBigUint64(off,w,true);off+=8}
  bad+=Number(!ok);calls++;
  return {u,v,bit:values[5],failed:!ok}
 }
 for(let n=1;n<=27;n++)for(let a=-n;a<=n;a++)for(let b=-(n-Math.abs(a));b<=n-Math.abs(a);b+=2){
  let seq=[...Array(Math.abs(a)).fill((a>=0?0:1)+(n%2)*2),...Array(Math.abs(b)).fill(b>=0?4:5)];
  while(seq.length<n)seq.push(0,1);
  let A=1n,R=1n;
  for(let t of seq){A*=mult[t][0];R*=mult[t][1]}
  let threshold=(Q*A+A+R-1n)/(A+R);
  if(threshold===0n||threshold>Q)throw Error("threshold");
  for(let x of [threshold-1n,threshold]){
    let t=seq.at(-1),r=invoke(t,n-1,(Q-x)*A/mult[t][0],x*R/mult[t][1]);
    if(r.failed||r.bit!==BigInt(x===threshold))throw Error("cell");
  }
  signatures++;
 }
 let p=Q-1n,q=1n;
 for(let k=0;k<15;k++){
   let y=invoke(k===0?0:1,k,p,q);p=y.u;q=y.v;
   carry_flips+=Number(y.bit);
 }
 for(let [t,n,l,r]of [[0,27,1n,1n],[6,0,Q,0n],[1,0,1n,1n],[2,8,0n,0n],[4,21,B*B-1n,1n],[5,25,1n,B*B]])invoke(t,n,l,r);
 if(Q*11n**27n>=B*B||Q*11n**28n<B*B)throw Error("age");
 return {signatures,calls,bad,final_bit:Number(q>=p),witness_positive_counts:carry_flips,digest:digest(raw.subarray(0,off))}
};
r.product=product(digest);
return r
};
export const emitObservation=()=>{let rows=["hia-asm.v1 hepta.hia.program.v9 hcsn_binary_evidence","fn observe20(data:readbuf,out:mutbuf) -> (u32) effects(read,write,trap) entry(init)","block init(data:readbuf,out:mutbuf)"],c=0,values=new Map(),make=(t,x)=>{let k='y'+(++c);rows.push("  "+k+":"+t+" = "+x);return k};
let num=(n,t='u64')=>{let key=n+t;if(!values.has(key))values.set(key,make(t,'const() {"value":'+n+'}'));return values.get(key)};
let op=(k,...a)=>make("u64",k+'('+a.join(',')+')'),logic=(k,...a)=>make('bool',k+'('+a.join(',')+')');
let add=(a,b)=>op("int.add.checked",a,b),sub=(a,b)=>op("int.sub.checked",a,b),mul=(a,b)=>op("int.mul.checked",a,b),div=(a,b)=>op("int.div.checked",a,b),sel=(a,b,c)=>op("select",a,b,c);
let ge=(a,b)=>logic("compare.ge",a,b),eq=(a,b)=>logic("compare.eq",a,b),both=(a,b)=>logic('bool.and',a,b);
let get=j=>op("buffer.load.u64.le","data",num(j*8,"usize")),put=(j,z)=>rows.push("  _ = buffer.store.u64.le(out,"+num(j*8,"usize")+","+z+")");
let zero=num(0),one=num(1),two=num(2),Q=num(16777216),twice=num(33554432),symbol=get(0);
let pass=ge(num(7),symbol),missing=eq(symbol,num(7)),ordinary=ge(num(5),symbol);
let even=sel(missing,one,zero),odd=even;
for(let [token,u,v]of [[0,16,4],[1,4,16],[2,12,3],[3,3,12],[4,11,4],[5,4,11]]){
 let present=eq(symbol,num(token));even=sel(present,num(u),even);odd=sel(present,num(v),odd)
}
let recovery=sel(ordinary,zero,one),sum=zero,z=zero,steps=[];
let order=Array.from({length:20},(_,m)=>2*(m%10)+Number(m<10));
for(let i of order){
 let x=get(i+1),check=ge(Q,x);pass=both(pass,check);
 let m=sel(check,x,zero);sum=add(sum,m);z=add(z,mul(m,i>=16?recovery:i%2?odd:even));steps.push(z)
}
let ok=both(both(pass,eq(sum,Q)),ge(z,one)),den=sel(ok,mul(z,two),one);
let prior=zero;
for(let j=0;j<20;j++){
 let prefix=div(add(mul(twice,steps[j]),z),den);
 put(order[j],sel(ok,sub(prefix,prior),zero));prior=prefix
}
put(20,sel(ok,zero,one));
rows.push('  ret('+num(0,'u32')+')','end','');return rows.join('\n')};
export function advance(ordered,previous,refs,shaText){
 if(ordered.length!==44762||new Set(ordered).size!==44762||ordered.some((o,k)=>!/^[a-f0-9]{40}$/.test(o)||k>0&&o<=ordered[k-1]))throw Error("ledger");
 function collect(bits){
  let keep=[],left=[];
  for(let i=0;i<ordered.length;i++)(bits&(1n<<BigInt(i))?left:keep).push(ordered[i]);
  return {covered:keep.length,remaining:left.length,covered_ids_sha256:shaText(JSON.stringify(keep)),remaining_ids_sha256:shaText(JSON.stringify(left)),remaining_zero_based_ledger_hex:bits.toString(16)}
 }
 let mask=BigInt("0x"+previous.remaining_zero_based_ledger_hex),before=collect(mask);
 if(previous.covered!==41774||before.remaining_ids_sha256!==previous.remaining_ids_sha256||before.covered_ids_sha256!==previous.covered_ids_sha256||before.covered!==previous.covered)throw Error("predecessor");
 for(let [,oid]of refs){
  let k=ordered.indexOf(oid);if(k<0||!(mask&(1n<<BigInt(k))))throw Error("not new");
  mask^=1n<<BigInt(k);
 }
 return {prior:before.covered,added:refs.length,...collect(mask)}
}


export const emitProduct=()=>{let rows=["hia-asm.v1 hepta.hia.program.v9 hcsn_evidence_product","fn evidence_product(data:readbuf,out:mutbuf) -> (u32) effects(read,write,trap) entry(init)","block init(data:readbuf,out:mutbuf)"],c=0,values=new Map(),make=(t,x)=>{let k='y'+(++c);rows.push("  "+k+":"+t+" = "+x);return k};
let num=(n,t='u64')=>{let key=n+t;if(!values.has(key))values.set(key,make(t,'const() {"value":'+n+'}'));return values.get(key)};
let op=(k,...a)=>make("u64",k+'('+a.join(',')+')'),logic=(k,...a)=>make('bool',k+'('+a.join(',')+')');
let add=(a,b)=>op("int.add.checked",a,b),sub=(a,b)=>op("int.sub.checked",a,b),mul=(a,b)=>op("int.mul.checked",a,b),div=(a,b)=>op("int.div.checked",a,b),sel=(a,b,c)=>op("select",a,b,c);
let ge=(a,b)=>logic("compare.ge",a,b),eq=(a,b)=>logic("compare.eq",a,b),both=(a,b)=>logic('bool.and',a,b);
let get=j=>op("buffer.load.u64.le","data",num(j*8,"usize")),put=(j,z)=>rows.push("  _ = buffer.store.u64.le(out,"+num(j*8,"usize")+","+z+")");
let zero=num(0),one=num(1),Q=num(16777216),base=num(1152921504606846976n),lim=num(1152921504606846975n),t=get(0),n=get(1);
let valid=both(ge(num(5),t),ge(num(26),n)),words=[];
for(let j=2;j<6;j++){let x=get(j),ok=ge(lim,x);valid=both(valid,ok);words.push(sel(ok,x,zero))}
let [ah,al,bh,bl]=words,hs=add(ah,bh),ls=add(al,bl),nonzero=ge(add(hs,ls),one);
let initok=both(eq(hs,zero),eq(ls,Q)),branch=sel(eq(n,zero),sel(initok,one,zero),sel(nonzero,one,zero));
valid=both(valid,eq(branch,one));
let a=zero,b=zero;
for(let [key,x,y]of [[0,4,1],[1,1,4],[2,4,1],[3,1,4],[4,11,4],[5,4,11]]){
 let match=eq(t,num(key));a=sel(match,num(x),a);b=sel(match,num(y),b)
}
let times=(h,l,f)=>{
 let prod=mul(l,f);
 let upper=add(mul(h,f),div(prod,base));
 valid=both(valid,ge(lim,upper));return [upper,op('int.rem.checked',prod,base)]
};
let [u,v]=times(ah,al,a),[p,q]=times(bh,bl,b);
let decision=sel(eq(u,p),sel(ge(q,v),one,zero),sel(ge(p,u),one,zero));
put(0,add(sel(valid,n,zero),sel(valid,one,zero)));[u,v,p,q,decision].forEach((k,i)=>put(i+1,sel(valid,k,zero)));put(6,sel(valid,zero,one));
rows.push('  ret('+num(0,'u32')+')','end','');return rows.join('\n')};
