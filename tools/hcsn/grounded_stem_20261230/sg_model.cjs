'use strict';
const {motor}=require('./sg_motor.json');
const {step,read}=require('./sg_motor.cjs');
const {f:{banks:[lex,,selector]}}=require('./nx_fit.json');
const {compact}=require('./bp_logic.cjs');
const {check,good}=require('./sv_form.cjs');
const {digest,norm}=require('./gsm_edit.cjs');
const methods=['transfer','lex','noColor','shift','vertical','idle','direct'];
const colors=['red','green','yellow','blue'],forms=['circle','square'];
const names=['walk','turn left','turn right'];
const clean=s=>typeof s==='string'?norm(s.replace(/,/g,' ')):'';
const valid=n=>Number.isInteger(n)&&n>=0&&n<4;
function parse(cmd){
  const s=clean(cmd),words=s.split(' ');
  const verbs=words.filter(w=>['walk','push','pull'].includes(w));
  const verb=verbs.length>1?'multiple':verbs[0]||'unknown';
  const compound=/\b(and|after|before|then|while|cautiously|hesitantly|spinning|zigzagging)\b/.test(s)||verbs.length>1;
  const size=/\b(small|big|large)\b/.test(s),m=s.match(/^walk to (?:a|the) (?:(red|green|yellow|blue) )?(circle|square)$/);
  const reason=compound?'compound':verb!=='walk'?'verb':size?'size':!m?'syntax':null;
  return {verb,compound,size,reason,color:m?.[1]??null,type:m?.[2]??null};
}
function direct(x,y,h,gx,gy){
  if(x===gx&&y===gy)return [3,h];
  const d=x!==gx?(x<gx?0:2):(y<gy?1:3);
  if(d===h)return [0,h];
  if(d===(h+1)%4)return [2,d];
  return [1,(h+3)%4];
}
function route(at,target,w,mode){
  const actions=[];
  let [x,y,h]=at;
  const end=reason=>({target,actions,end:[x,y,h],reason});
  if(mode==='idle')return end('idle');
  const visited=new Set();
  for(let n=0;n<=16;n++){
    const key=16*y+4*x+h;
    if(visited.has(key))return end('loop');
    visited.add(key);
    const [a,d]=mode==='direct'?direct(x,y,h,...target):step(x,y,h,...target,w,mode==='vertical');
    if(a===3)return end(actions.length?'done':'already');
    if(!valid(a)||!valid(d))return end('invalid');
    actions.push(names[a]);
    if(a===0){x+=[1,0,-1,0][h];y+=[0,1,0,-1][h]}
    h=d;
    if(!valid(x)||!valid(y))return end('bounds');
  }
  return end('limit');
}
function infer(obs,bank=selector,w=motor,mode='transfer'){
  check(good(bank)&&good(w)&&methods.includes(mode),'weights');
  const {cmd,grid,at,items}=obs,p=parse(cmd);
  const reject=reason=>({target:null,actions:[],end:at,reason});
  if(p.reason)return reject(p.reason);
  if(grid!==4||!Array.isArray(at)||at.length!==3||!at.every(valid)||!Array.isArray(items)||
     !items.every(o=>valid(o.x)&&valid(o.y)&&forms.includes(o.type)&&colors.includes(o.color)))return reject('scene');
  const api=compact(bank),k=read(bank,7,3,0);
  check(k===3||k===4,'selector role');
  const candidates=items.filter(o=>{
    const color=mode==='shift'?colors[(colors.indexOf(o.color)+1)%4]:o.color;
    const a=p.type===o.type,b=mode==='noColor'||!p.color||p.color===color;
    return mode==='direct'?a&&b:!!api.member(k-1,a,b);
  });
  if(!candidates.length)return reject('missing');
  if(candidates.length>1&&!['lex','noColor','shift'].includes(mode))return reject('ambiguous');
  const dist=o=>Math.abs(o.x-at[0])+Math.abs(o.y-at[1]);
  candidates.sort((a,b)=>dist(a)-dist(b)||a.x-b.x||a.y-b.y);
  const {x,y}=candidates[0];
  return route(at,[x,y],w,mode);
}
function one(obs){
  const out=methods.map(m=>infer(obs,m==='lex'?lex:selector,motor,m));
  check(JSON.stringify(out[0])===JSON.stringify(out[6]),'direct');
  if(Array.isArray(obs.items)){
    const reversed=infer({...obs,items:obs.items.slice().reverse()});
    check(JSON.stringify(out[0])===JSON.stringify(reversed),'order');
  }
  const {verb,compound,size,color}=parse(obs.cmd);
  return {verb,compound,size,colored:!!color,out};
}
function predict(q){
  check(Array.isArray(q)&&q.length,'no observations');
  return {input:digest(q),methods,items:q.map(one)};
}
module.exports={infer,selector,motor,lex,parse,route,one,predict,methods,clean};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(predict(JSON.parse(fs.readFileSync(process.argv[2],'utf8'))))+'\n');
}
