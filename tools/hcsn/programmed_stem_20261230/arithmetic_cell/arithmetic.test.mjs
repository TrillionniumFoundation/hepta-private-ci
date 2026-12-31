import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {makeArithmetic,restoreArithmetic,restoreFastArithmetic,probeArithmetic} from "./arithmetic.js";
import {tableArm,attentionArm} from "./controls.js";

const digest=v=>createHash("sha256").update(v).digest("hex");
const a=makeArithmetic(),w=a.weights(),identity=digest(w);
assert.equal(w.length,23040);
assert.ok(w.every(Number.isFinite));
const restored=restoreArithmetic(w);
const fast=restoreFastArithmetic(w);
const all={HCSN:restored,factored:fast,table:tableArm(),attention:attentionArm()};
w.fill(0);
assert.equal(digest(a.weights()),identity);
assert.equal(digest(restored.weights()),identity);
const empty=restoreArithmetic(w);
const W=restored.weights();
const altered=Float32Array.from(W,(v,i)=>i<1280?-v:v);
const toggled=restoreArithmetic(altered);
const ops=["add","sub","mul"];
const summary=()=>({n:0,ok:0,wrong:0,declined:0,minMargin:null,first:null});
const counts=()=>Object.fromEntries(ops.map(k=>[k,summary()]));
function record(row,out,expected,args){
  row.n++;
  if(!out)row.declined++;
  else {
    row.minMargin=Math.min(row.minMargin??Infinity,out.minMargin);
    const result=out.answer??out.carry.concat(out.digit);
    if(result===expected)row.ok++;
    else row.wrong++;
  }
  if(!row.first&&row.n!==row.ok)row.first={args,expected,result:out??null};
}
const units={},whole={},primitiveCalls={};
for(const tag of Object.keys(all)){
  units[tag]=counts();whole[tag]=counts();primitiveCalls[tag]=0;
}
const failures={};
for(const k of ["reset","noWord","resetReady","uncoupled","blank","flipLowAdd"])failures[k]=counts();
const idle={count:0,answers:0,maxAbs:0};
let peakError=0,factorDelta=0,factorError=0,idleFast=0;
for(const op of ops)for(let x=0;x<10;x++)for(let k=0;k<128;k++){
  const {read,scores}=probeArithmetic(W,op,x,k);
  const reduced=fast.probe(op,x,k);
  scores.forEach((v,j)=>{factorDelta=Math.max(factorDelta,Math.abs(reduced.scores[j]-v))});
  if(k>=(op==="mul"?100:20)){
    assert.equal(reduced.read,null);idleFast=Math.max(idleFast,...reduced.scores.map(Math.abs));
    idle.count++;idle.answers+=Number(!!read);
    idle.maxAbs=Math.max(idle.maxAbs,...scores.map(Math.abs));
    continue;
  }
  const y=k%10,c=Math.trunc(k/10),v=op==="add"?x+y+c:op==="sub"?x-y-c:x*y+c;
  const carry=op==="sub"?Number(v<0):Math.trunc(v/10),digit=(v+10)%10;
  const label=String(carry)+digit;
  const args=[op,String(x),String(y),String(c)];
  const bcd=digit|(carry<<4);
  reduced.scores.forEach((val,j)=>{factorError=Math.max(factorError,Math.abs(val-((bcd&(1<<j))?1:-1)))});
  scores.forEach((val,j)=>{peakError=Math.max(peakError,Math.abs(val-((bcd&(1<<j))?1:-1)))});
  for(const [tag,reader] of Object.entries(all)){
    const out=reader.digit(...args);
    if(tag==="HCSN")assert.deepEqual(read,out);
    record(units[tag][op],out,label,args);
  }
  for(const name of Object.keys(failures)){
    const out=name==="blank"?empty.digit(...args):name==="flipLowAdd"?toggled.digit(...args):
      probeArithmetic(W,op,x,k,name).read;
    record(failures[name][op],out,label,args);
  }
}
assert.equal(idle.count,2440);
assert.equal(idle.answers,0);
assert.ok(peakError<1e-3&&factorError<1e-3&&factorDelta<1e-3&&idleFast<1e-3);
for(const count of Object.values(units))for(const r of Object.values(count))assert.equal(r.n,r.ok);
for(const op of ops)assert.equal(failures.blank[op].declined,failures.blank[op].n);
assert.equal(failures.flipLowAdd.add.wrong,200);

const invalid=[
  ["+", "1","2"],["sub","-1","2"],["mul","2.1","2"],["mul",1,"2"],
  ["add","","2"],["add","1"," 2"],["add","２","3"],["mul","9".repeat(33),"8"],
  ["add",null,"2"],["toString","1","2"],["add","1","2\n"]
];
for(const args of invalid)assert.equal(a.run(...args),null);
const badCells=[["add","1","2","2"],["sub","1","2","9"],["mul","3","4","10"],
                ["add",1,"2","0"],["add","x","1","1"],["mul","00","7","9"]];
for(const args of badCells)assert.equal(a.digit(...args),null);
assert.throws(()=>restoreArithmetic([]));
assert.throws(()=>restoreArithmetic(Float32Array.of(NaN)));
const broken=W.slice();broken[123]=NaN;
assert.throws(()=>restoreArithmetic(broken));

const scopes={cartesian:0,boundary:0,generated:0};
function verify(x,y,kind){
  scopes[kind]++;
  const a=BigInt(x),b=BigInt(y);
  for(const op of ops){
    const target=String(op==="add"?a+b:op==="sub"?a-b:a*b);
    for(const [tag,reader] of Object.entries(all)){
      const row=reader.run(op,x,y);
      record(whole[tag][op],row,target,[op,x,y]);
      if(row)primitiveCalls[tag]+=row.steps;
    }
  }
}
for(let i=0;i<100;i++)for(let j=0;j<100;j++)verify(String(i),String(j),"cartesian");
let seed=0x8159da3c;
function randomDigit(){
  seed^=seed<<13;seed^=seed>>>17;seed^=seed<<5;
  return String((seed>>>0)%10);
}
function random(n){return Array.from({length:n},randomDigit).join("")}
for(let n=1;n<=32;n++){
  const nine="9".repeat(n),zero="0".repeat(n),ten="1"+"0".repeat(n-1);
  for(const [x,y] of [[nine,"1"],["1",nine],[ten,"1"],["1",ten],[zero,nine],
                       [nine,nine],[zero,zero],[nine,zero],[ten,nine]])verify(x,y,"boundary");
  for(let r=0;r<5;r++)verify(random(n),random(1+(n*7+3*r)%32),"generated");
}
for(const count of Object.values(whole))for(const r of Object.values(count))assert.equal(r.n,r.ok);
assert.equal(primitiveCalls.HCSN,primitiveCalls.attention);
assert.equal(primitiveCalls.HCSN,primitiveCalls.factored);
assert.equal(primitiveCalls.HCSN,primitiveCalls.table);
const examples=[["add","13","57"],["sub","13","57"],["mul","13","57"],["mul","9".repeat(32),"9".repeat(32)]]
  .map(args=>({args,...restored.run(...args)}));
console.log(JSON.stringify({schema:"Arithmetic.1",identity,weightCount:W.length,nonzero:W.filter(v=>v!==0).length,
  bytes:{HCSN:W.byteLength,factored:W.byteLength+18*128*4,table:all.table.bytes,attention:all.attention.bytes},
  peakError,idle,factorDelta,factorError,idleFast,units,failures,invalid:invalid.length+badCells.length,whole,scopes,primitiveCalls,examples},null,2));
