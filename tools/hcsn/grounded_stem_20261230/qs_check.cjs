'use strict';
const {check}=require('./sv_form.cjs');
const {solve,inventory,coefficients}=require('./qs_solve.cjs');
const {proof,validate}=require('./qs_parse.cjs');
const {meaning,verify}=require('./qs_verify.cjs');
const {weights}=require('./qs_membership.json');
const {digest}=require('./gsm_edit.cjs');
const I=[0,1,2,3],K=5;
function brute(cap){
  const out=new Map();
  const means=Array.from({length:12},(_,j)=>meaning(j));
  for(let i=0;i<(cap+1)**4;i++){
    const x=I.map(j=>Math.floor(i/(cap+1)**j)%(cap+1));
    const [a,b,c,d]=x;
    const Y=[a+b+c+d,c+d,b+d,d];
    const V=means.map(h=>h.reduce((z,k,j)=>z+x[j]*k,0));
    for(let t=0;t<16;t++){
      const y=Y.map((v,j)=>(t>>>j)&1?v:null);
      if(y.some(n=>n>K))continue;
      const key=JSON.stringify(y);
      if(!out.has(key))out.set(key,V.map(v=>[v,v]));
      const r=out.get(key);
      for(const [j,v] of V.entries()){
        if(v<r[j][0])r[j][0]=v;if(v>r[j][1])r[j][1]=v;
      }
    }
  }
  return out;
}
function test(){
  const first=brute(K),next=brute(K+1),counts={},stamp=[];
  for(let i=0;i<(K+2)**4;i++){
    const y=I.map(j=>Math.floor(i/(K+2)**j)%(K+2)).map(v=>v===0?null:v-1),key=JSON.stringify(y);
    const a=first.get(key),b=next.get(key);
    for(let op=0;op<12;op++){
      const z=solve(y,op);verify(y,op,z);
      counts[z.status]=(counts[z.status]||0)+1;
      if(!a){check(!b&&z.status==='conflict','infeasible');stamp.push([0]);continue}
      check(z.low.v===a[op][0]&&b[op][0]===z.low.v,'lower');
      if(a[op][1]<b[op][1]){
        check(z.status==='unbounded','unbounded');stamp.push([1,z.low.v]);
      }else{
        check(z.high.v===a[op][1],'upper');stamp.push([2,z.low.v,z.high.v]);
      }
    }
  }
  let failCount=0,mutations=0;
  const fails=fn=>{try{fn()}catch{failCount++;return}throw Error('unchecked mutation')};
  for(let op=0;op<12;op++)for(let i=0;i<4;i++){
    const w=weights.map(r=>r.slice());
    w[4+(op>>2)][4*(op&3)+i]^=1;
    const y=[16,9,8,5],z=solve(y,op,w);
    fails(()=>verify(y,op,z));mutations++;
  }
  for(const [y,op,bad] of [
    [[12,8,7,null],3,z=>z.low.x[3]++],
    [[12,8,7,null],3,z=>z.low.dual.fill(0)],
    [[12,8,7,null],3,z=>z.high.dual.fill(0)],
    [[12,8,7,null],3,z=>z.status='unique'],
    [[null,8,7,null],0,z=>z.free=2],
    [[null,8,7,null],0,z=>z.second[0]++],
    [[3,8,7,null],3,z=>z.dual.fill(0)]
  ]){
    const z=solve(y,op);bad(z);fails(()=>verify(y,op,z));
  }
  const byText={};
  function expect(t,s,n){
    const z=proof(t);
    check(z.status===s,'surface '+s);
    if(z.status!=='unsupported')validate(t,z);
    if(n!==undefined)check(z.out===n,'answer');
    byText[s]=(byText[s]||0)+1;
  }
  for(let i=1;i<=128;i++){
    const N=4*i+3,A=2*i+1,B=3*i+1,D=i+1;
    const t='Kim has '+N+' apples. Kim has '+A+' red apples and '+B+' large apples. ';
    const u=t+'Kim has '+D+' large red apples. ';
    expect(t+'How many red apples does Kim have?','unique',A);
    expect(t+'How many apples are both red and large?','ambiguous');
    expect(t+'How many apples are not large?','unique',N-B);
    expect(t+'How many apples are red or large or both?','ambiguous');
    expect(t+'Kim has '+(A+1)+' large red apples. How many apples are red?','conflict');
    expect(u+'How many apples are red but not large?','unique',A-D);
    expect(u+'How many apples are large but not red?','unique',B-D);
    expect(u+'How many apples are neither red nor large?','unique',N-A-B+D);
    expect(u+'How many apples are red or large or both?','unique',A+B-D);
    expect(u+'How many apples are either red or large but not both?','unique',A+B-2*D);
    expect(u+'Max has 2 red apples. How many red apples does Max have?','unique',2);
    expect(u+'Max has 2 red apples. How many red apples are there?','unsupported');
    expect('Kim has '+A+' red apples. How many apples in total?','unbounded');
    expect('Kim has '+A+' red apples. She gave 2 apples. How many apples are red?','unsupported');
  }
  const t='Jin has 8 red apples and 3 green apples. How many red apples does Jin have?';
  const z=proof(t);check(validate(t,z)&&z.out===8,'prior failure');
  fails(()=>validate(t.replace('red apples does','green apples does'),z));
  const trillion=solve([10**12,10**12-1,10**12-1,null],3);
  check(trillion.low.v===10**12-2&&trillion.high.v===10**12-1,'large');
  return {minors:inventory.minors,nonsingular:inventory.nonzero,
    maxBases:Math.max(...inventory.bases.map(c=>c.length)),problems:stamp.length,counts,
    oracle:digest(stamp),mutations,failCount,byText,corrected:z.out};
}
module.exports={test};
if(require.main===module)process.stdout.write(JSON.stringify(test())+'\n');
