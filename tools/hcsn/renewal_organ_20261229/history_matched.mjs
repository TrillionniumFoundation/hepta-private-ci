// Read-only reproduction of a bounded set of numeric records and matched predictions.
// Input is a local directory keyed by Git blob ID. No imported project modules.
// We do not deserialize PyTorch objects. Only seven numbered raw buffers and byte order are decoded.
// The FIT record is prior R6285. 99 path instances resolve to 97 P ranks. Four ranks overlap the priority queue.
// Functions below are shared with a plain V8 runner which lacks Node built-ins.
import {readFileSync,writeFileSync,lstatSync,existsSync} from "node:fs";
import {join} from "node:path";
const FIT="585b8be5c616c82e54c2ee833a945ab5b25cb911", LOC=[[2118,"57b258b74d3b971b2e95ab2282a44c98e5160d18","candidate_880211_linear_clock.npz"],[2119,"77e78e6fc246ef066009e61089921f0469bab0ad","candidate_880211_renewal_clock.npz"],[2120,"be429360dd215aeb0cfee0f3d287705cec12476a","candidate_880211_tanh_rnn.npz"],[2121,"3cd3694235d738882efb161b9b012ff35860c1ef","candidate_880217_linear_clock.npz"],[2122,"c5b0325d750d0ab21ce8a32d439845a87345dc57","candidate_880217_renewal_clock.npz"],[2123,"82c85440a0bfa9039b05f40860d72e56e5fabec3","candidate_880217_tanh_rnn.npz"],[2124,"0e3fb2e70dc8be39b38edeccbd60a8212f23174c","candidate_880223_linear_clock.npz"],[2125,"152415eb72c206896da2f1c79381ffa6880d7534","candidate_880223_renewal_clock.npz"],[2126,"06f110d9821291058e3c8971fde428460a12c395","candidate_880223_tanh_rnn.npz"],[2127,"b9fcec213f8f47877033371a7f9a5a594944b054","evaluation_883501_880211_linear_clock_frozen.npz"],[2127,"b9fcec213f8f47877033371a7f9a5a594944b054","evaluation_883501_880211_linear_clock_joint.npz"],[2128,"16e62f721240abd6927d6dc4bdddba5db866bbcd","evaluation_883501_880211_renewal_clock_frozen.npz"],[2129,"1ed8b071d6674fc498c2fd42ffc2b9681038b336","evaluation_883501_880211_renewal_clock_joint.npz"],[2130,"6a45ee4a594bfb027f36ad6659ec22b93cce9a9e","evaluation_883501_880211_tanh_rnn_frozen.npz"],[2131,"1afa02333e53150deb761d9197a68887662ce791","evaluation_883501_880211_tanh_rnn_joint.npz"],[2132,"7dbaa54e49fb73ddc89ad341d8eb3d072d328a18","evaluation_883501_880217_linear_clock_frozen.npz"],[2133,"6e76246654f3f84a2f4bd4ea287a927a267c0062","evaluation_883501_880217_linear_clock_joint.npz"],[2134,"5f14390470bb5cbc8e448e80f6450b578adea68b","evaluation_883501_880217_renewal_clock_frozen.npz"],[2135,"9db20e00f6d22372728bf18244109ef673d029d8","evaluation_883501_880217_renewal_clock_joint.npz"],[2136,"e69e547859ed9dff01ad61e3647a066119c77ef4","evaluation_883501_880217_tanh_rnn_frozen.npz"],[2137,"a91c8fdb18d922df6f0f8bc7bbb2ee885b254dd8","evaluation_883501_880217_tanh_rnn_joint.npz"],[2138,"b8a24f7a3defd6e1912891e4c35c68b8fa4e448d","evaluation_883501_880223_linear_clock_frozen.npz"],[2139,"0b2b8026fef2737b02902ac4999147927b2eaea5","evaluation_883501_880223_linear_clock_joint.npz"],[2140,"4ceb967844902f33e8e4e5e88fd50d5c3dcea000","evaluation_883501_880223_renewal_clock_frozen.npz"],[2141,"2997f9fbc0d11f9e501255fa160fea910d8b29a8","evaluation_883501_880223_renewal_clock_joint.npz"],[2142,"0af7ea1ec2dc7f94f62060b8170d7313c68f61e2","evaluation_883501_880223_tanh_rnn_frozen.npz"],[2143,"57e0f177c616b0fe94995bcca99aad59110c0081","evaluation_883501_880223_tanh_rnn_joint.npz"],[2144,"20e94011ab2c60cbffd33dae54c798eb45b6d95b","evaluation_883503_880211_linear_clock_frozen.npz"],[2144,"20e94011ab2c60cbffd33dae54c798eb45b6d95b","evaluation_883503_880211_linear_clock_joint.npz"],[2145,"982f220e77317f407f76297ee93adcc705bf7ea5","evaluation_883503_880211_renewal_clock_frozen.npz"],[2146,"2c4a52f354598bd4487e350c0df63bbc43d6df1e","evaluation_883503_880211_renewal_clock_joint.npz"],[2147,"ccb516131a4173e8650b5cad55025fd6d2b076ff","evaluation_883503_880211_tanh_rnn_frozen.npz"],[2148,"44027bf7d33332a4e8f79ed544baef3c4be771a5","evaluation_883503_880211_tanh_rnn_joint.npz"],[2149,"3f7b5df6099860994b5a35507e9fd4c29b9c281b","evaluation_883503_880217_linear_clock_frozen.npz"],[2150,"b7f04cacf582dad7c923d9e6ad9d53a46b3bdf02","evaluation_883503_880217_linear_clock_joint.npz"],[2151,"5bd774768019239433fef8d1661eec2072d2a1da","evaluation_883503_880217_renewal_clock_frozen.npz"],[2152,"2c1853b7b8db4e386e5a05f9c89c76ed2cc3835f","evaluation_883503_880217_renewal_clock_joint.npz"],[2153,"c9293df16a13d528cb4006b6ff137ab40e166424","evaluation_883503_880217_tanh_rnn_frozen.npz"],[2154,"6363ff47be243ce1e3c53971aa625e7a41ba2aca","evaluation_883503_880217_tanh_rnn_joint.npz"],[2155,"31aefe665b9506b8ebb621191e49d4b1cc9c0715","evaluation_883503_880223_linear_clock_frozen.npz"],[2156,"92b3a00909d2f2cfe8c4e98007999c6fc2892ec7","evaluation_883503_880223_linear_clock_joint.npz"],[2157,"538ce8ad8bb55d611bf8bf327438b30f57c188f8","evaluation_883503_880223_renewal_clock_frozen.npz"],[2158,"35505a0c8073386b9689f6b9079e48fba35d9e78","evaluation_883503_880223_renewal_clock_joint.npz"],[2159,"e4a82fa859e3806d0d2666a8cb3109f380046a75","evaluation_883503_880223_tanh_rnn_frozen.npz"],[2160,"a632b5ba291d999dc0070461ecdde3db75897b43","evaluation_883503_880223_tanh_rnn_joint.npz"],[2509,"133e9cbb729754ce9d084af82e49387f4e97f626","forward-137-128/cold.npz"],[2510,"29bf3ccb487d6eac2d6de745ccf618e79983ba7b","forward-137-128/writes.pt"],[2511,"c4f39597727f6836e231896f20bf69b0792cd02c","forward-137-16/cold.npz"],[2512,"ae94f9df995c5a95a596ea3e895232b396a28ebf","forward-137-16/writes.pt"],[2513,"812dc346a448e9d8f7ac479c5b04c9dcbd7dc9b3","forward-311-128/cold.npz"],[2514,"41702c52674fceb3ad7e43f57a5cccd0bda7ed76","forward-311-128/writes.pt"],[2515,"ef7aca8ace30f9e2e7f56fcb0c1af8e4f79d4d72","forward-311-16/cold.npz"],[2516,"be5251bad729f84ce717988599459bf41f783486","forward-311-16/writes.pt"],[2517,"0026ecb3d9dda48ecf18be4739d0101accc76f2c","forward-557-128/cold.npz"],[2518,"9bae2899ad8b9636ef4de8134ca50be2f1e7845c","forward-557-128/writes.pt"],[2519,"7cfd94a4b2efba0ca254bd106651eaf06efeec1f","forward-557-16/cold.npz"],[2520,"dfdc3cecadeece546bf67c193c9bdfcfcb972637","forward-557-16/writes.pt"],[2521,"b8b38b7bdeffd259492cfd40455a7a0848825ae1","head-137-128/cold.npz"],[2522,"90dee56234c2ff836fe1f672a38f0b77f34efc10","head-137-128/writes.pt"],[2523,"ff96d86e138b8ee5b80360de4086523634b7977f","head-137-16/cold.npz"],[2524,"33caecf41d86197b8c2b451f130ce072d911804b","head-137-16/writes.pt"],[2525,"422520d8b204f8fab94050939ac5b66cde06e15f","head-311-128/cold.npz"],[2526,"3eea42992c183579535fede0a5a6ed77158cd68f","head-311-128/writes.pt"],[2527,"1b4c845772943983974f76aac00798b5f870e048","head-311-16/cold.npz"],[2528,"f55bc4607c4be247f0f85ef33eec23efb3d36c3d","head-311-16/writes.pt"],[2529,"21edc1a6caf547232192997614181794f204fcb5","head-557-128/cold.npz"],[2530,"8a7e6eff5285953b90803080cb9202ced03063df","head-557-128/writes.pt"],[2531,"deb77fa9120515d41ad43d907e5167c70a609493","head-557-16/cold.npz"],[2532,"f67915bb373089698070abee724e8dbbafb55f93","head-557-16/writes.pt"],[2533,"ed951eb048983878609ce06cc5029d88e9f5ff69","keep-137-16/cold.npz"],[2534,"ca48877ef707f600554c6a8fd74d2649a0fa20ea","keep-137-16/writes.pt"],[2535,"168b3bbe30654bf95bddc5d3f600a0ec4afe5cc0","keep-311-16/cold.npz"],[2536,"90d98abffe2315a6f1b8c5b8218b30dc184d446a","keep-311-16/writes.pt"],[2537,"3ce25a187b80ff99300a132f60436b13536744c4","keep-557-16/cold.npz"],[2538,"536693f9fa519666951da630dfd70802fa362d59","keep-557-16/writes.pt"],[2539,"cd7e1bc2d822b98424bb8395474c074993e2994c","same_site_bp-137-128/cold.npz"],[2540,"d5d9068e82be9ed6cf1fb8adbc3c4c4f340956a8","same_site_bp-137-128/writes.pt"],[2541,"17bc7749d4f436f6fd9d511f829f2b54f6201ff0","same_site_bp-137-16/cold.npz"],[2542,"1c7e2679ab20eaefd96e238dae9e63198c59ff12","same_site_bp-137-16/writes.pt"],[2543,"cd83ebd08a48a34a7574c8788bda2cebedd1c1ab","same_site_bp-311-128/cold.npz"],[2544,"be8069cb31bd2602dce6c2be2df367e43f1fb494","same_site_bp-311-128/writes.pt"],[2545,"305fbb3a4e310e5b21a45d721cc4ecde8445378f","same_site_bp-311-16/cold.npz"],[2546,"1bde38cc5f469a78929e66d8de239facb3ce88bc","same_site_bp-311-16/writes.pt"],[2547,"6289db9422ab8f88b6f865427c448b28947856d9","same_site_bp-557-128/cold.npz"],[2548,"fcd9176ca728aebc3b06929c48c088fd2e5e8f8f","same_site_bp-557-128/writes.pt"],[2549,"e5d0293a62807fc3b314fa75c94624776bbe48e2","same_site_bp-557-16/cold.npz"],[2550,"e6854587d8f6380366eaa487565e96b63b71f391","same_site_bp-557-16/writes.pt"],[2551,"4ce42704c1599bcae9711f5b01016e3cf161f7a1","shuffled-137-128/cold.npz"],[2552,"f437f5c1e6cb6714ee31f60cd3da49c388939239","shuffled-137-128/writes.pt"],[2553,"94d1700d9d584997c3a52f046a7d46eda07998c6","shuffled-137-16/cold.npz"],[2554,"2785bdc57b0a554d11cd3bf5d3b0166436ed2e75","shuffled-137-16/writes.pt"],[2555,"8573cdc25e00032fdbd72d8230ea4e4443f371bc","shuffled-311-128/cold.npz"],[2556,"183d5de35b74e217244bfcef3a8cd03a3c09eb11","shuffled-311-128/writes.pt"],[2557,"b74af96586dad5cf3e11b10d677021afc5ae0fb4","shuffled-311-16/cold.npz"],[2558,"b247921dd77beb91657007024f5de00c290307b4","shuffled-311-16/writes.pt"],[2559,"1684fc178644348575847b83a2f3ee0ae676d52a","shuffled-557-128/cold.npz"],[2560,"132d346cf485338b9a7bb7ed65de664d87c1fc65","shuffled-557-128/writes.pt"],[2561,"71d07b51c2b516d22ff0c2f8a0bdb8868aa00fed","shuffled-557-16/cold.npz"],[2562,"85607924180561154cfc5a8fb5b7956a5faf472a","shuffled-557-16/writes.pt"]];
const checked=(function receipt(raw, oid, jsonl){
 const abc='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
 const buf=new Uint8Array((raw.length>>2)*3);
 let value=0,n=0,num=0;
 for(const c of raw){if(c==='=')break;const i=abc.indexOf(c);if(i<0)throw new Error('base64');value=value<<6|i;n+=6;if(n>=8)buf[num++]=value>>(n-=8)}
 const data=buf.subarray(0,num);
 const label='blob '+num+'\0',total=label.length+num;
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
 if(Array.from(state,x=>(x>>>0).toString(16).padStart(8,'0')).join('')!==oid)throw Error('Git identity');
return data;});
const central=a=>{let dv=new DataView(a.buffer,a.byteOffset,a.byteLength),u=i=>dv.getUint16(i,true),U=i=>dv.getUint32(i,true),j=a.length-22;
if(U(j)!==0x06054b50||u(j+20)!==0||u(j+4)+u(j+6)!==0||u(j+8)!=u(j+10)||u(j+8)>250)throw Error("eocd");let t=U(j+16),total=0,list=[];
let end=t+U(j+12);if(end!==j&&!(end==j-76&&U(end)===0x06064b50&&U(j-20)===0x07064b50))throw Error('extent');
for(let k=0;k<u(j+8);k++){
 if(U(t)!==0x02014b50||u(t+8)&1)throw Error('central');
 let q=U(t+42),m=u(t+10),crc=U(t+16),size=U(t+24),length=U(t+20),n=u(t+28),p=t+46,off=q+30+u(q+26)+u(q+28),name=String.fromCharCode(...a.subarray(p,p+n));
 if(U(q)!==0x04034b50||u(q+8)!==m||u(q+6)&1||off+length>U(j+16)||String.fromCharCode(...a.subarray(q+30,q+30+u(q+26)))!==name||[0,8].indexOf(m)<0||name.includes('..')||name.startsWith('/'))throw Error('local');
 total+=size;if(total>8000000)throw Error('aggregate');
 list.push({name,m,crc,size,length,off});t=p+n+u(t+30)+u(t+32);
}
if(t!==end||new Set(list.map(x=>x.name)).size!==list.length)throw Error('invalid');
return list};
const inflate=(raw,len,checksum)=>{let n=raw.length,pos=0;if(len<0||len>3200000)throw Error('length');let out=new Uint8Array(len),j=0,bit=pos*8;
const take=k=>{let b=bit>>3,y=(raw[b]|raw[b+1]<<8|raw[b+2]<<16)>>(bit&7);bit+=k;return y&((1<<k)-1)};
const huff=ls=>{let mx=Math.max(...ls),a=new Int32Array(1<<mx),cum=0;for(let i=1;i<=mx;i++){cum*=2;for(let q=0;q<ls.length;q++)if(ls[q]==i){let r=cum++,w=0;for(let l=0;l<i;l++){w=w*2+(r&1);r>>=1}for(let k=w;k<a.length;k+=1<<i)a[k]=q*16+i}}
return ()=>{let i=a[take(mx)];if(!i)throw Error("bad code");bit+=i%16-mx;return i>>4}}
let last=0;while(!last){last=take(1);let typ=take(2);if(!typ){bit=(bit+7)&~7;let z=take(16),v=take(16);if(z+v!==65535)throw Error("bad block");while(z-->0)out[j++]=take(8);continue}
let lit,dis;if(typ===1){lit=huff(Array.from({length:288},(_,k)=>k<144?8:k<256?9:k<280?7:8));dis=huff(Array(32).fill(5))}else if(typ===2){let a=257+take(5),b=1+take(5),c=4+take(4),ls=Array(19).fill(0),seq=[];for(let i=0;i<c;i++)ls[[16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15][i]]=take(3);let nxt=huff(ls);while(seq.length<a+b){let f=nxt();if(f<16)seq.push(f);else{let val=f==16?seq.at(-1):0,n=f==16?3+take(2):f==17?3+take(3):11+take(7);while(n-->0)seq.push(val)}}lit=huff(seq.slice(0,a));dis=huff(seq.slice(a))}else throw Error("type")
for(;;){if(j>len||bit>=n*8)throw Error("overrun");let x=lit();if(x<256)out[j++]=x;else if(x===256)break;else{let l=x-257,more=(l>>2)-1;let r=l<8?l+3:l===28?258:3+((4+(l%4))<<more)+take(more),d=dis(),de=(d>>1)-1;let step=d<4?1+d:1+((2+(d&1))<<de)+take(de);if(step>j)throw Error("bad offset");while(r-->0){out[j]=out[j-step];j++}}}}
if(j!==len)throw Error("length");let crc=-1;let table=Array.from({length:256},(_,i)=>{for(let m=0;m<8;m++)i=(i>>>1)^(i&1?0xedb88320:0);return i});for(let b of out)crc=(crc>>>8)^table[(crc^b)&255];if((~crc)>>>0!==checksum)throw Error('checksum');return out};
function parseNPY(v){
 if(v[0]!==147||String.fromCharCode(...v.slice(1,6))!=='NUMPY'||v[6]!==1||v[7]!==0)throw Error('npy');
 let len=v[8]+256*v[9];if(len>1024)throw Error("header");
 let raw=String.fromCharCode(...v.slice(10,10+len)),h=/^\{'descr': '(<f4|<f8|<i8|<U\d+|\|b1|\|u1)', 'fortran_order': (False|True), 'shape': \(([\d ,]*)\), \}\s*$/.exec(raw);
 if(!h||h[2]!=='False')throw Error("numeric structure");
 let dims=h[3].split(',').map(z=>z.trim()).filter(Boolean).map(Number);
 let n=dims.reduce((a,b)=>a*b,1),k=h[1],step=k.startsWith('<U')?Number(k.slice(2))*4:Number(k.slice(2));
 if(10+len+n*step!==v.length)throw Error('payload');
 let data=v.slice(10+len),arr=null;
 if(k=='<f4')arr=new Float32Array(data.buffer);
 if(k=='<f8')arr=new Float64Array(data.buffer);
 if(k=='<i8')arr=Float64Array.from(new BigInt64Array(data.buffer),x=>Number(x));
 if(k=='|u1'||k=='|b1')arr=data;
 if(arr&&arr.some(v=>!Number.isFinite(v)))throw Error('nonfinite')
 return {arr,dims,data};
}
function unpack(b,isPT){
 const table=central(b),result={};
 let words=0;
 for(let t of table){
  if(isPT&&!/^writes\/data\/\d+$/.test(t.name)&&t.name!=='writes/byteorder')continue;
  let view=b.subarray(t.off,t.off+t.length),raw;
  if(t.m===8)raw=inflate(view,t.size,t.crc);
  else{
   raw=view.slice();
   let crc=-1;for(let a of raw)crc=crc>>>8^CRC[(crc^a)&255];
   if((~crc)>>>0!==t.crc||raw.length!==t.size)throw Error("CRC");
  }
  if(isPT){
   if(t.name==='writes/byteorder'){if(String.fromCharCode(...raw)!=='little')throw Error('byte order');continue}
   if((raw.length&3)!==0)throw Error('storage alignment');
   let arr=new Float32Array(raw.buffer);if(arr.some(x=>!Number.isFinite(x)))throw Error('storage not finite');
   result[t.name.split('/').at(-1)]={arr,data:raw,dims:[arr.length]};words+=arr.length;
  } else {
   if(!/^[a-z0-9_]+\.npy$/i.test(t.name))throw Error('not an array');
   let x=parseNPY(raw);result[t.name.slice(0,-4)]=x;words+=x.arr?.length??0;
  }
 }
 return {tensors:result,words};
}
const CRC=Array.from({length:256},(_,i)=>{for(let m=0;m<8;m++)i=(i>>>1)^(i&1?0xedb88320:0);return i});
function heldout(loadBlob){
 function ok(cond,message){if(!cond)throw Error(message)}
 function same(x,y){return x.length===y.length&&x.every((d,i)=>d===y[i])}
 function mse(x,y){ok(x.length===y.length,'shape');let s=0;for(let i=0;i<x.length;i++)s+=(x[i]-y[i])**2;return s/x.length}
 const avg=x=>x.reduce((s,t)=>s+t,0)/x.length;
 const rec=JSON.parse(String.fromCharCode(...checked(loadBlob(FIT),FIT))).attempts;
 const cs={},evals=[],baseline={},clips={},storages={};let bytes=0,arrays=0,elements=0;
 for(let [i,oid,tag] of LOC){
  let raw=checked(loadBlob(oid),oid),{tensors:a,words}=unpack(raw,tag.endsWith('.pt'));
  bytes+=raw.length;arrays+=Object.keys(a).length;elements+=words;
  if(tag.startsWith('candidate_')){
   let v=rec.find(n=>n.candidate_file===tag),k=v.selected_checkpoint_index,g=v.selected_frozen_index;
   let lookup=arr=>arr.indexOf(Math.min(...arr));
   ok(k===lookup(v.all_checkpoint_validation_mse)&&g===lookup(v.frozen_head_grid.map(x=>x.validation_mse)),'selection');
   let pre=a.training_preupdate_parameters.arr,post=a.training_postupdate_parameters.arr,check=a.checkpoint_parameters.arr;
   let f=a.frozen_parameters.arr.slice(121*g,121*g+121),j=check.slice(121*k,121*k+121);
   ok(pre.length===80*121&&post.length===pre.length&&a.optimizer_step.arr[0]===80,'optimizer trace');
   ok(same(pre.slice(121),post.slice(0,-121))&&same(post.slice(-121),a.last_parameters.arr),'training chain');
   for(let l=0;l<9;l++){
    let t=a.checkpoint_steps.arr[l];ok(t===10*l,'grid');
    ok(same(check.slice(121*l,121*l+121),t?post.slice((t-1)*121,t*121):pre.slice(0,121)),'checkpoint');
   }
   let initial=a.initial_parameters_before_head.arr;
   ok(same(f.slice(0,112),initial.slice(0,112)),'frozen parameters');
   cs[v.seed+'_'+v.arm]={frozen:f,joint:j,center:a.center.arr,scale:a.scale.arr,step:v.selected_step,
    hidden_changes:j.slice(0,112).filter((s,m)=>s!==initial[m]).length,displacement:Math.sqrt(121*mse(j,f))};
  }else if(tag.startsWith('evaluation_')){
   let m=/^evaluation_(\d+)_(\d+)_(.+)_(joint|frozen)\.npz$/.exec(tag);
   let key=m[2]+'_'+m[3],q=cs[key],w=q[m[4]];
   for(let cond of Object.keys(a).filter(x=>x.endsWith('__prediction')).map(x=>x.split('__')[0])){
     let x=a[cond+'__features'].arr,y=a[cond+'__target'].arr,p=a[cond+'__prediction'].arr;
     ok(x.length===256*8&&y.length===256&&p.length===256,'dimensions');
     let qid=m[1]+'_'+cond;
     if(baseline[qid])ok(same(y,baseline[qid]),'paired target');else baseline[qid]=y;
     let err=0;
     for(let r=0;r<y.length;r++){
       let h=w[120];
       for(let k=0;k<8;k++)h+=((x[8*r+k]-q.center[k])/q.scale[k])*w[112+k];
       err=Math.max(err,Math.abs(h-p[r]));
     }
     let d=mse(y,p),scale=avg(Array.from(y,t=>t*t));
     evals.push({arm:m[3]+'_'+m[4],init:m[2],split:m[1],cond,err,mse:d,nmse:d/scale});
   }
  }else{
   let [name,file]=tag.split('/');
   if(file==='writes.pt'){
     let stream=Object.keys(a).sort().map(k=>a[k].arr);
     ok(stream.length===7&&stream.filter(t=>t.length===7680).length===6&&stream.filter(t=>t.length===24576).length===1,'flat storage sizes');
     storages[name]=stream;
   }else{
     let ids=a.ids.data,y=a.labels.arr,z=a.scores.arr;
     if(baseline.crema){ok(same(ids,baseline.crema[0])&&same(y,baseline.crema[1]),'clip order')}
     else baseline.crema=[ids,y];
     ok(y.length===1311&&z.length===1311*72,'cohort');
     let ll=0,hit=0,hitMask=[];
     for(let j=0;j<1311;j++){
       let row=z.subarray(72*j,72*j+72),top=Math.max(...row),pred=row.indexOf(top);
       let correct=Number(pred===y[j]);hit+=correct;hitMask.push(correct);
       ll+=top+Math.log(row.reduce((s,t)=>s+Math.exp(t-top),0))-row[y[j]];
     }
     clips[name]={nll:ll/1311,correct:hit,hitMask};
   }
  }
 }
 ok(Object.keys(cs).length===9&&evals.length===216&&Object.keys(clips).length===27&&Object.keys(storages).length===27,'boundaries');
 let clock={},arms=Array.from(new Set(evals.map(t=>t.arm))).sort(),domains=Array.from(new Set(evals.map(t=>t.cond))).sort();
 for(let arm of arms){
   let d=evals.filter(t=>t.arm===arm);
   clock[arm]={mse:avg(d.map(t=>t.mse)),normalized_mse:avg(d.map(t=>t.nmse)),
   domain_mse:Object.fromEntries(domains.map(c=>[c,avg(d.filter(t=>t.cond===c).map(t=>t.mse))]))};
 }
 let comparisons={};
 for(let mode of ['frozen','joint'])for(let control of ['linear_clock','tanh_rnn']){
  let vals=evals.filter(t=>t.arm==='renewal_clock_'+mode).map(t=>{
   let alt=evals.find(s=>s.arm===control+'_'+mode&&s.cond===t.cond&&s.init===t.init&&s.split===t.split);
   return t.nmse-alt.nmse;
  });
  comparisons[mode+'_minus_'+control]={n:vals.length,negative:vals.filter(t=>t<0).length,mean:avg(vals)};
 }
 let groups={},individual=[];
 for(let [name,row]of Object.entries(clips)){
   let [method,seed,steps]=name.split('-'),parent='keep-'+seed+'-16',raw=storages[name],prev=storages[parent];
   let changed=raw.map((buf,j)=>buf.filter((v,k)=>v!==prev[j][k]).length);
   let gained=0,lost=0;
   row.hitMask.forEach((h,k)=>{let d=h-clips[parent].hitMask[k];if(d>0)gained++;if(d<0)lost++});
   ok(gained-lost===row.correct-clips[parent].correct,'paired conservation');
   let s={seed:+seed,steps:+steps,nll:row.nll,correct:row.correct,gained,lost,changed_values:changed.reduce((s,v)=>s+v,0),changed_buffers:changed.filter(v=>v>0).length};
   (groups[method+'_'+steps]??=[]).push(s);
 }
 for(let key of Object.keys(groups)){
   let u=groups[key];ok(u.length===3,'three seeds');
   groups[key]={nll:avg(u.map(x=>x.nll)),hits:u.reduce((s,x)=>s+x.correct,0),rows:u};
 }
 let byCandidate=Object.fromEntries(Object.entries(cs).map(([k,v])=>[k,{step:v.step,hidden_changes:v.hidden_changes,displacement:v.displacement}]));
 return {paths:LOC.length,objects:new Set(LOC.map(t=>t[1])).size,bytes_by_path:bytes,arrays_by_path:arrays,numeric_elements_by_path:elements,clock:{byCandidate,arms:clock,comparisons,max_abs_prediction_difference:Math.max(...evals.map(t=>t.err)),scalar_predictions:256*evals.length},crema:groups};
}

const [cache,outpath]=process.argv.slice(2);
if(!cache)throw Error('use node history_heldout.mjs CACHE OUTPUT');
const readBlob=oid=>{
 if(!/^[a-f0-9]{40}$/.test(oid)) throw Error('bad identifier');
 const f=join(cache,oid);
 const s=lstatSync(f);
 if(!s.isFile()||s.isSymbolicLink()||s.size>600000)throw Error('cache item unavailable');
 return readFileSync(f).toString('base64');
};
if(outpath==='--partial-test'){
 let n=0;
 for(const [,oid,tag] of LOC){
   if(!existsSync(join(cache,oid)))continue;
   const raw=checked(readBlob(oid),oid);
   unpack(raw,tag.endsWith('.pt'));
   n++;
 }
 if(!n)throw Error('empty partial check');
 console.log({partial:n});
}else{
 if(!outpath)throw Error('missing output');
 writeFileSync(outpath,JSON.stringify(heldout(readBlob),null,2)+'\n',{flag:'wx'});
}
