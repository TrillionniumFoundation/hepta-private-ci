'use strict';
const fs=require('node:fs'),crypto=require('node:crypto'),ok=require('node:assert/strict').ok;
const archive=fs.readFileSync(__dirname+'/pf_saturation_result.json','utf8');
const candidate=fs.readFileSync(process.argv[2],'utf8');
function info(text){
  return {bytes:Buffer.byteLength(text),sha256:crypto.createHash('sha256').update(text).digest('hex')};
}
const ref=JSON.parse(archive),node=JSON.parse(candidate);
const groups={},examples=[];
let mismatch=0,exact=0,checked=0,coefficients=0,integers=0,counters=0,maximum=0;
function compare(a,b,p=''){
  if(a!==null&&typeof a==='object'){
    ok(b!==null&&typeof b==='object'&&Array.isArray(a)===Array.isArray(b),p);
    ok(JSON.stringify(Object.keys(a).sort())===JSON.stringify(Object.keys(b).sort()),p);
    for(const k of Object.keys(a))compare(a[k],b[k],p+'/'+k);
    return;
  }
  checked++;
  ok(typeof a===typeof b,p);
  const isCoefficient=p.startsWith('/bank/')&&p.includes('/w/');
  const isCount=/\/(N|correct|loss|repair|flips|squares|plus|minus|equal|small|changed|far|hist\/\d+)$/.test(p);
  coefficients+=Number(isCoefficient);integers+=Number(Number.isInteger(a));
  counters+=Number(isCount);
  if(a===b){exact++;return}
  mismatch++;
  ok(!isCoefficient&&!isCount&&typeof a==='number'&&Number.isFinite(b),p);
  ok(!Number.isInteger(a)&&!Number.isInteger(b)&&!p.endsWith('/diff')&&!p.endsWith('/accuracy'),p);
  const error=Math.abs(a-b);maximum=Math.max(maximum,error);
  const g=p.split('/')[1]+':'+p.split('/').at(-1);
  const group=groups[g]??={changes:0,peak:0};
  group.changes++;group.peak=Math.max(group.peak,error);
  if(examples.length<12)examples.push({path:p,archived:a,other:b,error});
}
compare(ref,node);
ok(coefficients===384&&counters>2000);

const receipt=require('./pf_saturation_dual.json');
ok(receipt.commit===ref.namespace&&receipt.episodes===96&&receipt.coreCalls===15744);
const cpu={counts:0,marginDelta:0,fields:0,peakNormError:0};
for(let i=0;i<6;i++){
  const r=receipt.results[i],s=ref.slice.results[i];
  ok(r.name===s.name&&Object.keys(r.correct).length===23);
  for(const [k,n] of Object.entries(r.correct)){ok(s.scores[k].correct===n);cpu.counts++}
  for(let k=0;k<2;k++){
    ok(r.small[k]===s.margin[k].small);
    cpu.marginDelta=Math.max(cpu.marginDelta,Math.abs(r.minAbs[k]-s.margin[k].min),
                             Math.abs(r.peakDrift[k]-s.margin[k].drift));
  }
}
for(const [id,sha] of Object.entries(receipt.fieldHashes)){
  const [rep,key]=id.split('_'),f=ref.bank[rep][key];
  const bytes=new Uint8Array(192),view=new DataView(bytes.buffer);
  f.w.flat().forEach((x,i)=>view.setFloat32(4*i,x,true));
  ok(crypto.createHash('sha256').update(bytes).digest('hex')===sha,id);
  ok(receipt.authored[id]<=12&&receipt.norms[id]<=12);
  cpu.peakNormError=Math.max(cpu.peakNormError,Math.abs(receipt.norms[id]-f.storedNorm));
  cpu.fields++;
}
ok(cpu.counts===138&&cpu.marginDelta<1e-11&&cpu.fields===8&&cpu.peakNormError<1e-10);

console.log(JSON.stringify({cpu,archive:info(archive),other:info(candidate),checked,exact,mismatch,
  identicalCoefficients:coefficients,identicalIntegerFields:integers,
  identicalCountFields:counters,maximum,groups,examples},null,2));
