// Synthetic trajectory audit. No source from the snapshots is evaluated.
export const analyse=async(readGit,digest)=>{
 const ck=(b,m)=>{if(!b)throw Error(m)};
 const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 const refs=[["P9600","4639398bd5cd385eae9429d23699a6a35ad708c5",137863,"c128dd57936ce1f113b745223deb3ad8e1055b7002cf6373b0d8daedcafb2d1c","76f6e91285ff25926eda2c7bf57f70e99431c6ec"],["P9608","a6c872c4d368581c4d5542d9ceed5451c92ff112",102846,"b07378052e70e0ad97978f74398b2db0fda02bb3eae9041c51f70f9caac4a35e","76f6e91285ff25926eda2c7bf57f70e99431c6ec"],["P9609","77e7e100eae414a3eda585915e3159e519dc1869",453637,"33049a15099c3e8634b0a5575f63040ead4031d90c5e0a6f4697600b5cf794a9","96c0492c690c3fae8ffd07b1b5e743e6092839ee"],["P9610","f0b0c5caaddb956c8042b43590f660aae3a082ff",320000,"7841646107a2185147133d11a7a4b8caad3ff8768ae24a3463409ee419b62543","96c0492c690c3fae8ffd07b1b5e743e6092839ee"],["P9611","1f22b9b65bd9583e717e3f4080109ad7bbf7feda",319504,"137dc096434e4a3184e0641af58198342269711c69f14d2be9cd8af27b3f38ca","96c0492c690c3fae8ffd07b1b5e743e6092839ee"],["R16079","fdcf6af7418991642ae533b521c80d27526f2362",10420,"74e8a4cae1734762579a65608b8350ba8545bb1be79df2de657eaf2e4b65b079","76f6e91285ff25926eda2c7bf57f70e99431c6ec"],["R16118","5ef1a938556ef17577e64382c2d8994989eda827",9883,"3a116df6012930de71c44747838d7ab077e4e6bc41c30f493cce523846658793","76f6e91285ff25926eda2c7bf57f70e99431c6ec"],["R16774","eaaee16af2febb3049b59734720f8930c9700eb9",17425,"a71e0504039f65fde804b31bd015475ce78f67e409073a5a6e9bd86c58e8d6db","76f6e91285ff25926eda2c7bf57f70e99431c6ec"]];
 const {gz}=(()=>{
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
 const replay=(records,input,singleMode=false)=>{
const f=Math.fround,check=(b,m)=>{if(!b)throw Error(m)};
const loss=(z,a,zt,at)=>z.reduce((s,x,j)=>s+((x-zt[j])**2+.25*(a[j]-at[j])**2)/z.length,0);
const span=(a,b)=>Math.abs(a-b),rest=f(Math.log(67));
const direct=(initial,zstar,astar,active)=>{
 const Q=2**24,round=x=>{let y=Math.floor(x);return x-y===.5?y+y%2:Math.round(x)};
 let a=0;for(let k=0;k<16;k++)a=Math.floor((350*a+Q+200)/400);
 const zcopy=initial.map(v=>round((1+v)*Q)/Q-1);
 const loss=(z,adapt)=>z.reduce((s,x,j)=>s+((x-zstar[j])**2+.25*(adapt[j]-astar[j])**2)/initial.length,0);
 const constant=x=>initial.map(()=>x);
 let rho=Math.min(...astar),high=Math.max(...astar),max=Math.max(...initial.map((z,i)=>Math.abs(z-zstar[i])));
 return {n:initial.length,maximum_distance:max,target_adaptation_range:[rho,high],q24_a:a,identity:loss(initial,constant(0)),held_with_recorded:loss(initial,active),minimax:loss(initial,constant(.02*(1-.875**16))),q24:loss(zcopy,constant(a/Q)),live_mean:loss(initial,constant(active.reduce((s,y)=>s+y,0)/active.length))}
};
let xbad=0,badDrift=0,steps=0,norm=0,maxLoss=0,nQ=0,nR=0,minQ=Infinity,minR=Infinity,kmax=0,first,maximum_theta=0;
let hist=records.history,full=[...hist.map(t=>t.trajectory),records.final_trajectory],losses=[],retained;
check(hist.length===12,"history");
function step(z,a,h,drive,center){
 let q=f(h[0]),r=f(h[1]);minQ=Math.min(minQ,q);minR=Math.min(minR,r);nQ=Math.max(nQ,q);nR=Math.max(nR,r);
 check(q>=0&&r>=0&&r<=1,"range");
 let C=f(f(.04)*r),E=f(f(.15)*q);
 let b=f(f(f(f(drive-f(f(.5)*f(z-center)))-E)-C)+a),y=f(f(C-a)/f(.4));
 return [b,y,f(z+f(f(.05)*b)),f(a+f(f(.05)*y))]
}
for(let [i,t] of full.entries()){
 let z=[],a=[],target,aux;
 if(singleMode){
  let v=input.training,c=t.z||t.x,center=t.z?rest:0,dr=t.drift_dz_da||t.drift_dx_da;
  target=v.target_z||v.target_x;aux=v.target_adaptation;
  let seed=v.initial_z||v.initial_x;
  check(v.adaptation_loss_weight===.25&&c.length===17&&seed.length===8,"fixture");
  for(let j=0;j<8;j++){
   check(seed[j]===c[0][j]&&t.adaptation[0][j]===v.initial_adaptation[j],"init");
   for(let k=0;k<16;k++){
    let [u,g,p,q]=step(c[k][j],t.adaptation[k][j],t.readout_Q_R_x[k][j],v.drive[k][j],center);
    badDrift+=Number(u!==dr[k][j][0])+Number(g!==dr[k][j][1]);
    xbad+=Number(p!==c[k+1][j])+Number(q!==t.adaptation[k+1][j]);steps+=2;
   }
   z.push(c[16][j]);a.push(t.adaptation[16][j]);
  }
  first=seed
 }else{
  target=input.target_z2;aux=input.target_a2;
  first=input.initial_state.map(r=>r[2]);
  check(input.loss_a_weight===.25&&t.state.length===17,"fixture");
  for(let j=0;j<8;j++){
   check(t.state[0][j].every((v,i)=>v===input.initial_state[j][i]),"initial");
   for(let k=0;k<16;k++){
    let link=f(t.layer1.Q_R_x[k][j][2]),dr2=f(input.drive2[k][j]+f(f(.2)*link));
    check(link===t.links[k][j]&&dr2===t.used_drive2[k][j],"drive");
    for(let [layer,old,drive]of [[t.layer1,0,input.drive1[k][j]],[t.layer2,2,dr2]]){
     let s=t.state[k][j],one=step(s[old],s[old+1],layer.Q_R_x[k][j],drive,rest);
     for(let l=0;l<2;l++){badDrift+=Number(one[l]!==t.drift[k][j][old+l]);xbad+=Number(one[2+l]!==t.state[k+1][j][old+l]);steps++}
     for(let r=0;r<9;r++){
      let raw=old===0?t.raw_theta1[r]:f(t.raw_theta2[r]+f(.5*link));
      let base=old===0?input.base1[r]:input.base2[r];
      let theta=old===0?layer.effective_theta[r]:layer.effective_theta[k][j][r];
      maximum_theta=Math.max(maximum_theta,span(theta/base,1+.03*Math.tanh(raw)));kmax++;
     }
    }
   }
   z.push(t.state[16][j][2]);a.push(t.state[16][j][3]);
  }
 }
 let l=loss(z,a,target,aux);losses.push(l);
 let ref=i===12?records.final_loss:(singleMode?hist[i].terminal_loss_before_update:hist[i].loss_before_update);
 maxLoss=Math.max(maxLoss,span(l,ref));
 if(i===12)retained=direct(first,target,aux,a);
}
let monotonic=losses.every((v,i)=>i===0||v<=losses[i-1]);
return {updates:steps,mismatching_drifts:badDrift,mismatching_updates:xbad,maximum_theta,theta_coordinates:kmax,maxLoss,monotonic,losses,limits:[minQ,nQ,minR,nR],retained}
};
 const bounds=(inputs,t)=>{
const scale=2n**64n*40n**16n*2000n,unit=10n**15n,rests=Math.fround(Math.log(67));
const raw=x=>{let y=BigInt(x*2**64);if(Number(y)/2**64!==x)throw Error('not dyadic');return y*(scale>>64n)};
const check=x=>{if(!x)throw Error("bound invariant")};
const mu=(a,n)=>a*39n**BigInt(n)/40n**BigInt(n);
const lambda=(a,n)=>a*7n**BigInt(n)/8n**BigInt(n);
let robustSum=0n;
function solve(index){
 let z=raw(inputs.initial_state[index][2]),A=raw(inputs.initial_state[index][3]);
 check(A===0n);
 for(let k=0;k<16;k++){
  let tmp=39n*z+raw(rests)+2n*raw(t.used_drive2[k][index]);
  check(tmp%40n===0n);z=tmp/40n
 }
 const tz=raw(inputs.target_z2[index]),ta=raw(inputs.target_a2[index]);
 let best=null,jbest=-1,cap=z;
 for(let n=15;n>=0;n--){
   let h=mu(scale/2000n,n)-lambda(scale/400n,n),d=lambda(scale/200n,n);
   if(h>0n)cap+=h;
   let u=tz-z,v=ta-A;
   let choices=[[0n,1n],[1n,1n],[u,h],[v,d],[4n*u*h+v*d,4n*h*h+d*d]];
   for(let [a,b]of choices){
    if(b<0n){a=-a;b=-b}
    if(b===0n||a<0n||a>b)continue;
    let dx=u*b-h*a,dy=v*b-d*a;
    let numerator=4n*(dx>0n?dx*dx:0n)+dy*dy,den=4n*b*b*scale*scale;
    if(!best||numerator*best.den<best.numerator*den){best={numerator,den};jbest=n}
   }
   z+=h;A+=d
 }
 let d=scale/32n,pad=scale/32768n;
 let from=raw(inputs.initial_state[index][2]);
 let gap=from-d-cap-2n*(d-mu(d,16))-pad;
 if(gap>0n)robustSum+=gap*gap;
 check((tz-from<=d)&&(from-tz<=d)&&ta>=0n&&ta<=A);
 return {index,n:jbest,floor:Number(unit*best.numerator/best.den)}
}
let per=Array.from({length:8},(_,i)=>solve(i)),total=per.reduce((s,p)=>s+BigInt(p.floor),0n);
let d=scale/32n,round=scale/(1n<<24n),high=(scale-lambda(scale,16))/25n,represented=295928n*round;
let maxa=high-represented>represented?high-represented:represented;
let numer=4n*(d+round)**2n+maxa**2n,den=4n*scale**2n;
let conservative=(unit*numer+den-1n)/den,under=unit*robustSum/(8n*scale**2n);
check(under>conservative);
return {robust_lower_floor:Number(under),q24_upper_ceil:Number(conservative),per,scale:Number(unit),floor:Number(total/8n),ceil:Number((total+15n)/8n)}
};
 let binary={},data={};
 for(let [id,oid,n,h]of refs){
  let v=await readGit(oid);
  ck(v.length===n&&digest(v)===h,"identity");
  binary[id]=v
 }
 let one=binary.P9610,two=binary.P9611,both=new Uint8Array(one.length+two.length);both.set(one);both.set(two,one.length);
 binary.P9610=both;delete binary.P9611;
 for(let [id,buf]of Object.entries(binary)){
   if(buf[0]===31)buf=gz(buf);
   let txt="";for(let i=0;i<buf.length;i+=12000)txt+=String.fromCharCode(...buf.subarray(i,i+12000));
   data[id]=JSON.parse(decodeURIComponent(escape(txt)))
 }
 let p=data.R16774,x=data.P9609,checks=data.P9610;
 ck(checks.protocol_sha256===x.protocol_sha256&&Object.keys(checks.modes).length===4,"protocol");
 let modes=Object.values(checks.modes);
 for(let m of modes){
   ck(m.loss===x.initial_loss&&eq(m.trajectory.state,x.history[0].trajectory.state)&&eq(m.trajectory.used_drive2,x.history[0].trajectory.used_drive2),"modes")
 }
 let za=data.R16079.training,xb=data.R16118.training;
 ck(eq(za.drive,xb.drive)&&eq(za.target_adaptation,xb.target_adaptation)&&eq(xb.target_adaptation,p.target_a2),"repeated inputs");
 const rest=Math.fround(Math.log(67));
 ck(za.initial_z.every((v,j)=>v===Math.fround(rest+xb.initial_x[j]))&&za.target_z.every((v,j)=>v===Math.fround(rest+xb.target_x[j])),"shift");
 let results={};
 for(let [id,pin] of [["P9600","R16079"],["P9608","R16118"],["P9609","R16774"]]){
   let r=replay(data[id],data[pin],id!=="P9609");results[id]=r;
   ck(r.mismatching_drifts===0&&r.mismatching_updates===0&&r.maximum_theta<2e-7&&r.maxLoss<5e-9,"trajectory");
 }
 let traj=[...x.history.map(z=>z.trajectory),x.final_trajectory],cert=traj.map(t=>bounds(p,t));
 let response_shift=Math.max(...traj.flatMap(t=>t.used_drive2.flatMap((v,j)=>v.map((u,i)=>Math.abs(u-x.final_trajectory.used_drive2[j][i])))));
 const trace=(samples,digest)=>{
 let bytes=new Uint8Array(17657*56),out=new DataView(bytes.buffer),pos=0,calls=0,failed=0,Q=1n<<24n,MX=(1n<<64n)-1n;
 const test=(f,x,y,a)=>{
  let valid=f<=1n&&x<=8n*Q&&y<=8n*Q&&a<=Q;
  let z=valid?(f?x:y):0n;
  let t=valid&&!f?(350n*a+Q+200n)/400n:0n;
  let e=valid?0n:1n;
  for(let v of [f,x,y,a,z,t,e]){out.setBigUint64(pos,v,true);pos+=8}
  calls++;failed+=Number(e);return [z,t]
 };
 let even=x=>{let j=Math.floor(x);return BigInt(x-j===0.5?j+(j%2):Math.round(x))};
 for(let vec of samples)for(let [j,z]of vec.entries()){
  let [y,b]=test(1n,even((z+1)*Number(Q)),8n*Q,Q);
  for(let i=0;i<16;i++)[y,b]=test(0n,BigInt(i*104729+19*j)%(8n*Q),y,b);
 }
 const range=[0n,1n,Q,8n*Q,8n*Q+1n,MX];
 for(let f of [0n,1n,2n,MX])for(let x of range)for(let y of range)for(let a of [0n,1n,295928n,Q,Q+1n,MX])test(f,x,y,a);
 for(let a=0n;a<=Q;a+=1024n)test(0n,a,8n*Q-a,a);
 return {trace:digest(bytes),calls,errors_expected:failed}
};
 return {refs,integer_trace:trace([za.initial_z,xb.initial_x,p.initial_state.map(r=>r[2])],digest),archive_sha256:digest(both),reports:results,mode_count:modes.length,forward_equal:true,shared_drive:true,single_shift_exact:true,repeated_adaptation_target:true,response_shift,cert}
};
export function advance(ordered,previous,refs,shaText){
 if(ordered.length!==44762||new Set(ordered).size!==44762||ordered.some((o,k)=>!/^[a-f0-9]{40}$/.test(o)||k>0&&o<=ordered[k-1]))throw Error("ledger");
 function collect(bits){
  let keep=[],left=[];
  for(let i=0;i<ordered.length;i++)(bits&(1n<<BigInt(i))?left:keep).push(ordered[i]);
  return {covered:keep.length,remaining:left.length,covered_ids_sha256:shaText(JSON.stringify(keep)),remaining_ids_sha256:shaText(JSON.stringify(left)),remaining_zero_based_ledger_hex:bits.toString(16)}
 }
 let mask=BigInt("0x"+previous.remaining_zero_based_ledger_hex),before=collect(mask);
 if(previous.covered!==41766||before.remaining_ids_sha256!==previous.remaining_ids_sha256||before.covered_ids_sha256!==previous.covered_ids_sha256||before.covered!==previous.covered)throw Error("predecessor");
 for(let [,oid]of refs){
  let k=ordered.indexOf(oid);if(k<0||!(mask&(1n<<BigInt(k))))throw Error("not new");
  mask^=1n<<BigInt(k);
 }
 return {prior:before.covered,added:refs.length,...collect(mask)}
}

