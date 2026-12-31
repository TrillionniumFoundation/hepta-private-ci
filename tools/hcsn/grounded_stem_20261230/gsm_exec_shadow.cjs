'use strict';
// Mathematical replay of exactly the used fragment, NOT the repository HIA interpreter.
const {graph}=require('./gsm_exec_build.cjs');
const {check,forms,run}=require('./gsm_front.cjs');
const {sha}=require('./gsm_edit.cjs');
const seal=require('./gsm_seal.json');
const source=require('./gsm_exec_hia.json');
check(JSON.stringify(source)===JSON.stringify(graph()),'builder');
const CAP=2147483647n;
function shadow(){
  const [f]=source.functions;
  const blocks=new Map(f.blocks.map(b=>[b.id,b]));
  const log={calls:0,returned:0,denied:0,steps:0};
  const handlers={
    const:(a,b,c,attrs)=>BigInt(attrs.value),
    'compare.ge':(a,b)=>a>=b,'bool.and':(a,b)=>a&&b,select:(a,b,c)=>a?b:c,
    'int.mul.checked':(a,b)=>a*b,'int.add.checked':(a,b)=>a+b,'int.sub.checked':(a,b)=>a-b,
    'int.div.checked':(a,b)=>a/b,'int.rem.checked':(a,b)=>a%b
  };
  function ratio(...args){
    check(args.length===5&&args.every(Number.isSafeInteger),'number');
    let id=f.entry,data=args.map(BigInt);
    log.calls++;
    for(let tick=0;tick<3;tick++){
      const b=blocks.get(id),env=new Map();
      check(b.params.length===data.length,'arity');
      b.params.forEach((param,i)=>env.set(param.name,data[i]));
      for(const op of b.ops){
        const [x,y,z]=op.args.map(s=>env.get(s));
        const t=handlers[op.op](x,y,z,op.attrs);
        check(typeof t==='boolean'||typeof t==='bigint'&&BigInt.asIntN(64,t)===t,'integer');
        env.set(op.out[0].name,t);
      }
      log.steps+=b.ops.length+1;
      const u=b.term;
      if(u.op==='ret'){log.returned++;return u.values.map(k=>Number(env.get(k)))}
      if(u.op==='trap'){log.denied++;return null}
      const branch=env.get(u.cond)?u.then:u.else;
      data=branch.args.map(k=>env.get(k));id=branch.target;
    }
    throw Error('nonterminal');
  }
  return {ratio,log};
}
function reference(code,a,b,c,d){
  if(code<0||code>4||a<0||b<1||c<0||d<1||[a,b,c,d].some(t=>t>CAP))return null;
  if(code===4)return c||d!==1||a===0||a%b?null:[a/b,1];
  if(code<=1&&(a*d>CAP||b*c>CAP))return null;
  const [n,k]=[[a*d+b*c,b*d],[a*d-b*c,b*d],[a*c,b*d],[a*d,b*c]][code];
  return n<0||k<=0||n>CAP||k>CAP?null:[n,k];
}
function test(){
  const {ratio,log}=shadow();
  const inputs=[-1,0,1,2,3,46341,2147483647,2147483648];
  for(let k=-1;k<=5;k++)for(const a of inputs)for(const b of inputs)for(const c of inputs)for(const d of inputs){
    const arg=[k,a,b,c,d];
    check(JSON.stringify(ratio(...arg))===JSON.stringify(reference(...arg)),'reference mismatch');
  }
  return log;
}
function evaluate(expr,ops,ratio){
  const st=[];
  for(const token of expr){
    const code='+-*/'.indexOf(token);
    if(code<0){st.push('abcde'.includes(token)?ops[token.charCodeAt(0)-97]:[{1:1,w:7,y:12,m:60}[token],1]);continue}
    const rhs=st.pop(),lhs=st.pop(),v=ratio(code,...lhs,...rhs);
    if(!v)return null;
    st.push(v);
  }
  check(st.length===1,'stack');
  return ratio(4,...st[0],0,1)?.[0]??null;
}
function full(raw){
  check(sha(raw)===seal.trial.sha256,'private proposal');
  const trial=JSON.parse(raw),{ratio,log}=shadow(),byLanguage={};
  for(const l of ['en','zh']){
    let tested=0,valid=0,branches=0;
    for(const {obs:x,out} of trial[l]){
      if(!x){check(out[4]===null,'missing');continue}
      const values=forms[x.row-4].map(f=>{
        const y=evaluate(f,x.ops,ratio);
        check(y===run(f,x.ops),'program');
        tested++;valid+=y!==null;return y;
      });
      const selected=x.j<0?null:values[x.j];
      check(selected===out[4],'selected');branches++;
    }
    byLanguage[l]={tested,valid,branches};
  }
  return {source:sha(JSON.stringify(source)),trial:seal.trial.sha256,probe:test(),panel:log,byLanguage};
}
module.exports={test,full,evaluate};
if(require.main===module){
  const path=process.argv[2];
  process.stdout.write(JSON.stringify(path?full(require('node:fs').readFileSync(path,'utf8')):test())+'\n');
}
