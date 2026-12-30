// Standalone replay of the same V8 scanner. Never imports or executes inspected files.
// Input lines carry [rank,Git-blob-id,is-json-lines]. All paths remain local.
import {readFileSync,lstatSync,writeFileSync} from 'node:fs';
import {join} from 'node:path';
const scan=(function receipt(raw, oid, jsonl){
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
 let txt;
 try{let lines=[];for(let i=0;i<num;i+=12000)lines.push(String.fromCharCode(...data.subarray(i,i+12000)));
 txt=lines.join('').replace(/[\x80-\xff]+/g,s=>decodeURIComponent([...s].map(c=>'%'+c.charCodeAt(0).toString(16)).join('')))}
 catch{return [num,5,0,0]}
 let bits=0,count=0;
 try{
  const rows=jsonl?txt.split('\n').filter(s=>/[^ \r\t]/.test(s)):[txt];let kind=jsonl?3:0;
  for(let s of rows){
    let val=JSON.parse(s);count++;
    if(!jsonl)kind=Array.isArray(val)?2:typeof val==='object'&&val!==null?1:0;
    if(!val||typeof val!=='object'||Array.isArray(val))continue;
    for(let [k,t] of Object.entries(val)){
     k=k.toLowerCase();
     if(/^(?:pass|passed|passing|accepted|adopted|admitted|qualified|success|released|closed|all_pass|all_passed)$/.test(k))bits|=t===true?1:t===false?2:0;
     if(/^(?:returncode|exit_code|exit_status|process_exit_code)$/.test(k)&&typeof t==='number'&&t!==0)bits|=4;
     if(/^(?:loss|accuracy|nll|metrics|scores|error_rate|brier|mean_squared_error|f1|reward|score|utility|test_accuracy|test_loss|test_metrics)$/.test(k))bits|=8;
     if(/^(?:optimizer_steps|training_steps|optimization_steps|gradient_steps|backward_steps)$/.test(k)&&typeof t==='number')bits|=t===0?16:t>0?32:0;
     if(/^(?:model|weight|weights|checkpoint|parameter|coefficients|delta_weights|parameters|readout)_sha256$/.test(k)&&typeof t==='string'&&/^[a-f0-9]{64}$/.test(t))bits|=64;
     if(/^(?:negative_result|failed|rejected|negative|rollback|invalid)$/.test(k)&&t===true)bits|=128;
     if(/^(?:pretrained|pretrained_model|used_pretrained|uses_pretrained|external_pretraining|backprop|used_bp|used_autograd)$/.test(k)&&t===true)bits|=256;
    }
  }
  if(!count)return [num,4,0,0];
  return [num,kind,count,bits];
 }catch{return [num,4,count,0]}
});
const [input,cache,target]=process.argv.slice(2);
if(!target)throw Error('node history_receipt.mjs LOCAL_MAP CACHE NEW_RESULT');
const rows=JSON.parse(readFileSync(input,'utf8'));
const result=[];
for(const [i,b,jsonl] of rows){
 if(!/^[a-f0-9]{40}$/.test(b)||!Number.isInteger(i)||typeof jsonl!=='boolean')throw Error('invalid replay item');
 const p=join(cache,b),stat=lstatSync(p);
 if(!stat.isFile()||stat.isSymbolicLink()||stat.size>2625000)throw Error('file bound');
 result.push([i,...scan(readFileSync(p).toString('base64'),b,jsonl)]);
}
writeFileSync(target,JSON.stringify(result),{flag:'wx'});
