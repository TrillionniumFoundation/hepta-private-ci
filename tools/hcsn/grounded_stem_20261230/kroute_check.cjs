'use strict';
// External reader. Re-evaluates the same immutable packet with no SQLite or Python.
const fs = require('node:fs'), crypto = require('node:crypto');
const sha = x => crypto.createHash('sha256').update(x).digest('hex');
const enc = JSON.stringify;
const oldF = '17d0dfc93575748e6677bbe5baa76301843a4f011e08114defe7c8697a220301';
const newF = '87a32361ead15c42e561464c8e41180c0dac76a4b6b5bc2e0dd0731803583c2f';
const manifest = '5c74202c205d79c2d02c7cf4cca6f816a8cf5dbcace584bed671141f54d666b3';
const approved = 'e67eafa0ca1427b1b5cc37128858373a927589ddfa3d914dbfea2c07aab5a75c';
const regions = ['AF','AS','EU','NA','OC','SA'];
function check(ok,why){if(!ok)throw Error(why)}
function stable(x) {
  if(Array.isArray(x))return x.map(stable);
  if(x && typeof x==='object')
    return Object.fromEntries(Object.keys(x).sort().map(k=>[k,stable(x[k])]));
  return x;
}
function same(x,y){return enc(stable(x))===enc(stable(y))}
function load(name) {
  const str=fs.readFileSync(name,'utf8').replace(/\n$/,'');
  check(str.length<=32768&&/^[\x20-\x7e]+$/.test(str),'packet size');
  const x=JSON.parse(str);
  check(enc(x)===str,'canonical JSON');
  return x;
}
function base64(text,size){
  const bytes=Buffer.from(text,'base64');
  check(bytes.length===size && bytes.toString('base64')===text,'base64');
  return bytes;
}
function unpack(bytes,i){
  let x=0n;
  for(let j=11;j>=0;j--)x=x*256n+BigInt(bytes[i+j]);
  check(x<11n**27n,'unused high values');
  return x.toString(11).padStart(27,'0').split('').reverse().map(v=>parseInt(v,11));
}
function decode(d,id){
  check(d.length===27&&d.every(v=>Number.isInteger(v)&&v>=0&&v<=10),'digit');
  const a=[];
  for(let k=0;k<24;k+=3)a.push(d[k]+11*(d[k+1]+11*d[k+2]));
  check(a[0]===id&&a.slice(1).every(v=>v<=1017||v===1023),'identity or edge');
  const checks=[0,0,0];
  for(let i=1;i<=24;i++){
    checks[0]+=d[i-1];
    checks[1]+=(i%11)*d[i-1];
    checks[2]+=Math.floor(i/11)*d[i-1];
  }
  check(checks.every((v,j)=>v%11===d[24+j]),'row check');
  return a.slice(1);
}
function weights(rows) {
  const raw=new Uint8Array(1017*27*4), view=new DataView(raw.buffer);
  let at=0;
  for(const v of rows.flat()){view.setFloat32(at,v,true);at+=4}
  check(at===raw.length,'matrix extent');
  return sha(raw);
}
function inspect(rows,queries,lex) {
  const links=rows.map((d,j)=>decode(d,j+1));
  const names=new Map(lex.map(([id,kind,code])=>[id,[kind,code]]));
  function value(i,t){
    const pair=names.get(i);
    check(pair && pair[0]===t,'lexical type');
    return pair[1];
  }
  const counts=regions.map(()=>0), missing=[], lines=[];
  for(const [pos,[id,city]] of queries.entries()){
    const country=links[id-1][1];
    if(country===0){missing.push(pos);continue}
    const kind=value(country,'country');
    const r=value(links[country-1][2],'region');
    const m=value(links[country-1][3],'money');
    check(regions.includes(r),'region');
    counts[regions.indexOf(r)]++;
    lines.push([city,kind,r,m].join(',')+'\n');
  }
  const plan=sha(enc(regions.map((r,i)=>[r,100,100+10*counts[i]])));
  return {rows:lines.length,missing,counts,af:counts[0],body:sha(lines.join('')),plan};
}
function expected(obj){
  check(same(Object.keys(obj).sort(),['lex','old','patch','queries','v']),'keys');
  const {v,old,patch,queries,lex}=obj;
  const packet=sha(enc([v,old,patch,queries,lex]));
  check(packet===manifest,'source packet');
  const dense=base64(old,12204), changed=base64(patch,42);
  const rows=Array.from({length:1017},(_,i)=>unpack(dense,12*i));
  const result={v,packet,weights:[],history:[],checks:{single:81,wrong_address:1,stale:1,
                  coherent_row:1,damaged_undo:1,repeat_undo:1},reopens:3,removed:true};
  function snap(){
    result.weights.push(weights(rows));
    result.history.push(inspect(rows,queries,lex));
  }
  snap();
  const inverse=[];
  for(let j=0;j<3;j++){
    const id=changed[j*14]+256*changed[j*14+1], d=unpack(changed,14*j+2);
    check(id===2+j,'patch id');
    const before=decode(rows[id-1],id), after=decode(d,id);
    check(before.every(k=>!k)&&after.every((v,k)=>v===(k===1?540:0)),'scope');
    inverse.push([id,rows[id-1]]);
    rows[id-1]=d;
  }
  snap();
  for(const [id,d] of inverse.reverse())rows[id-1]=d;
  snap();
  result.plan=result.history[1].plan;
  check(same(result.weights,[oldF,newF,oldF]) && result.plan===approved,'matrix or plan');
  check(same(result.history[0],result.history[2]),'rollback');
  check(same(result.history[0].missing,[4,24,25]) && result.history[0].rows===23 &&
        same(result.history[0].counts,[2,5,10,1,2,3]),'old coverage');
  check(!result.history[1].missing.length && result.history[1].rows===26 &&
        same(result.history[1].counts,[5,5,10,1,2,3]),'new coverage');
  check(result.history[0].body==='39cb37950fddb7b238f37c5caac08a3ac0a072a1a20168079c622d9a64713829'&&
        result.history[1].body==='b70b31b1b5eee5cc5981f6071a082add544c64624db2706815ab41a25df3f2d1','cards');
  return result;
}
function verify(obj,record) {
  const oracle=expected(obj);
  function validate(r){check(same(r,oracle),'different receipt')}
  validate(record);
  const rejected=[];
  function fault(name,edit) {
    const y=JSON.parse(enc(record));
    edit(y);
    try{validate(y)}catch(e){check(e.message==='different receipt','test');rejected.push(name);return}
    throw Error(name);
  }
  fault('input',r=>r.packet='');
  fault('skip',r=>r.history.splice(1,1));
  fault('group',r=>{r.history[1].counts[2]--;r.history[1].counts[3]++});
  fault('wrong_af',r=>r.history[1].af=4);
  fault('weight',r=>r.weights[1]=r.weights[0]);
  fault('stale',r=>r.history[2]=r.history[1]);
  fault('omitted_control',r=>delete r.checks.single);
  fault('cleanup',r=>r.removed=false);
  return {verified:true,plan:record.plan,weights:record.weights,rows:record.history.map(t=>t.rows),
          af:record.history.map(t=>t.af),negative:rejected.length};
}
if(require.main===module){
  check(process.argv.length===4,'usage: node kroute_check.cjs packet.json result.json');
  console.log(enc(verify(load(process.argv[2]),load(process.argv[3]))));
}
module.exports={verify,expected,decode};
