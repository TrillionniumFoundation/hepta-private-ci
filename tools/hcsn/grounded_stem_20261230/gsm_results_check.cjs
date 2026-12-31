'use strict';
// Works from published aggregate counts alone. No questions, answers or trial files.
const seal=require('./gsm_seal.json');
const fit=require('./gsm_fit.json');
const result=require('./gsm_results.json');
const {createHash}=require('node:crypto');
function need(x){if(!x)throw Error('aggregate conflict')}
function fraction(a,b){
  const c=10n**9n;
  return {numerator:String(a),denominator:String(b),rounded:Number((2n*a*c+b)/(2n*b))/1e9};
}
function tail(gain,loss){
  const n=gain+loss;
  let choose=1n,upper=0n;
  for(let i=0;i<=n;i++){
    if(i>=gain)upper+=choose;
    choose=choose*BigInt(n-i)/BigInt(i+1);
  }
  return fraction(upper,1n<<BigInt(n));
}
function verify(v){
  const {N,scores:s,vs,cost,reach:r,gate:g}=v;
  need(v.commit===createHash('sha256').update(JSON.stringify(seal)+'\n').digest('hex'));
  need(N===250&&seal.N===N&&JSON.stringify(s.direct)===JSON.stringify(s.stream));
  need(cost.writes===fit.changes.length&&cost.changedBits===fit.batches.reduce((t,x)=>t+x.bits,0));
  const tests={};
  for(const [k,a] of Object.entries(s)){
    need(a.both+a.enOnly+a.zhOnly+a.neither===N);
    need(a.en.right===a.both+a.enOnly&&a.zh.right===a.both+a.zhOnly);
    need(a.answeredBoth>=a.equalNonempty&&a.equalNonempty>=a.equalWrongBoth);
    for(const l of ['en','zh']){
      need(a[l].right+a[l].wrong+a[l].skip===N&&a[l].skip===s.fixed[l].skip);
      need(a[l].right<=r[l].oracle&&r[l].oracle<=r[l].covered&&r[l].covered<=N);
      need(cost[l].parsed*16===cost[l].forms&&N-cost[l].parsed<=a[l].skip);
    }
    need(a.both<=r.bothUpper&&a.en.right+a.zh.right<=r.pooled.oracle);
    if(k==='stream')continue;
    const b=vs[k];tests[k]={};
    for(const l of ['en','zh','both']){
      const {gain:x,loss:y,tiedRight:c,tiedFail:d}=b[l];
      need([x,y,c,d].every(n=>Number.isSafeInteger(n)&&n>=0)&&x+y+c+d===N);
      need(x+c===(l==='both'?s.stream.both:s.stream[l].right));
      need(y+c===(l==='both'?a.both:a[l].right));
      tests[k][l]={net:x-y,exchangeableOneSided:tail(x,y)};
    }
  }
  const passes=k=>tests[k].both.net>0&&tests[k].en.net>=0&&tests[k].zh.net>=0;
  need([['simple','vsSimple'],['fixed','vsFixed'],['pool','vsPool'],['joint','vsJoint']]
    .every(([k,field])=>passes(k)===g[field]));
  need(g.isolation===(seal.audit.overlap===0&&v.mismatch===0));
  need(g.primary===(g.isolation&&g.vsSimple&&g.vsFixed));
  need(g.beyondBatch===(g.isolation&&g.vsPool&&g.vsJoint));
  need(r.bothUpper===Math.min(r.en.oracle,r.zh.oracle,Math.floor(r.pooled.oracle/2),r.compatibleBoth));
  need(r.compatibleBoth<=r.rawBoth&&r.rawBoth<=Math.min(r.en.covered,r.zh.covered));
  return {N,tests,streamBoth:s.stream.both,unreachableBoth:N-r.rawBoth,
    additionalAtLeast:r.rawBoth-r.bothUpper,residualAtMost:r.bothUpper-s.stream.both};
}
module.exports={verify,tail};
if(require.main===module)process.stdout.write(JSON.stringify(verify(result))+'\n');
