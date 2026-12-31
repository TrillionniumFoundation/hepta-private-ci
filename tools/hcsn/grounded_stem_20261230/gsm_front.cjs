'use strict';
// A restricted grammar. Each program is postfix, operands a..e in text order.
// No file handles, solution labels, example identifiers or persistent state.
const {forms,init}=require('./gsm_weights.json');
const check=(x,m)=>{if(!x)throw Error(m)};
const good=W=>Array.isArray(W)&&W.length===8&&W.every((r,i)=>Array.isArray(r)
  &&r.length===16&&r.every((v,s)=>Number.isInteger(v)&&v>=0&&v<16&&(i>=4||v===4*(s%4)+i)));
const EN='zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty'.split(' ');
const TENS='twenty thirty forty fifty sixty seventy eighty ninety'.split(' ');
function chinese(s){
  let k=0,v=0;for(const x of s){
    if('十百千'.includes(x)){v+=(k||1)*({十:10,百:100,千:1000})[x];k=0}
    else k=k*10+'零一二三四五六七八九'.indexOf(x.replace('两','二').replace('〇','零'));
  }return v+k;
}
function simplify(t){
  let s=t.normalize('NFKC').toLowerCase().replace(/(?<=\d),(?=\d{3}\b)/g,'')
    .replace(/\b(?:two[ -]thirds)\b/g,' 2/3 ').replace(/\bthree[ -](?:quarters|fourths)\b/g,' 3/4 ')
    .replace(/\b(?:one |a )?(half|third|quarter)\b/g,(_,m)=>' 1/'+({half:2,third:3,quarter:4})[m]+' ')
    .replace(/\b(?:twice|double[ds]?)\b/g,' 2 times ').replace(/\btriple[ds]?\b/g,' 3 times ')
    .replace(/\b(?:one|a) dozen\b/g,' 12 ').replace(/\bdozens?\b/g,' times 12 ')
    .replace(/一共|一起|一直|一样|一下|统一|同一|每一|一旦|一开始|第一天|第一个/g,m=>({一共:'总共',每一:'每'})[m]||' ')
    .replace(/一半|半数/g,' 1/2 ').replace(/翻倍|加倍/g,' 2 倍 ')
    .replace(/[一二两三四五六七八九十零〇百千]+/g,m=>' '+chinese(m)+' ')
    .replace(/(\d+)\s*分之\s*(\d+)/g,' $2/$1 ')
    .replace(/(\d+(?:\.\d+)?)\s*万/g,' $1 倍 10000 ')
    .replace(/百分之\s*(\d+)/g,' $1% ');
  s=s.replace(new RegExp('\\b('+TENS.join('|')+')[ -]('+EN.slice(1,10).join('|')+')\\b','g'),
    (_,a,b)=>''+((TENS.indexOf(a)+2)*10+EN.indexOf(b)))
    .replace(new RegExp('\\b('+EN.concat(TENS).join('|')+')\\b','g'),m=>''+(EN.includes(m)?EN.indexOf(m):(TENS.indexOf(m)+2)*10))
    .replace(/(\d+(?:\.\d+)?)\s*percent\b/g,'$1%');
  return s;
}
function extract(t){
  const s=simplify(t), ops=[], events=[];
  const lex=/(\d+(?:\.\d+)?(?:\/\d+|%)?|\.\d+)|(\b(?:total|sum|combined|both|altogether|all|together|additional|add(?:ed|s)?|overall|altogether|including|plus)\b|总计|合计|一共|总共|合起来|总数|加上|之和|总和|另外)|(\b(?:left|less|fewer|difference|remaining|remain(?:s|ed)?|gave|gives?|lost|sold|ate|used|spent|spends?|removed|reduced|more than|more .{1,22}? than|minus|short|discount|off|profit|change|rest)\b|剩下?|还剩|还差|还需要|少了?|卖出|给了|失去|花了|用掉|减少|减去|折扣|利润|差额|其余|找回|比.{1,13}多)|(\b(?:each|every|per|apiece|hourly|daily|weekly|monthly|yearly|rate|costs?)\b|每|各|一个要|单价|价格)|(\btimes?\s+(?:as|more|the|than)\b|\btimes\b|倍|乘以)/gu;
  for(const m of s.matchAll(lex)){
    if(m[1]){
      const str=m[1], parts=str.replace('%','').split('/'),digits=parts[0].split('.'), k=digits[1]?.length||0;
      const a=Number(digits.join('')),b=10**k*Number(parts[1]||1)*(str.endsWith('%')?100:1);
      if(!Number.isSafeInteger(a)||!Number.isSafeInteger(b)||b<1||a>100000000||b>100000000)return null;
      ops.push([a,b]);if(str.includes('/')||str.includes('%'))events.push(3);
    }else events.push(m[2]?0:m[3]?1:m[4]?2:3);
  }
  if(ops.length<2||ops.length>5||events.length>128)return null;
  return {ops,events:events.filter((v,i)=>v===2||events[i-1]!==v)};
}
const cap=2147483647,constants={1:[1,1],w:[7,1],y:[12,1],m:[60,1]};
function run(form,ops){
  const stack=[];for(const op of form){
    if(/[abcde]/.test(op))stack.push(ops[op.charCodeAt(0)-97]);
    else if(constants[op])stack.push(constants[op]);
    else{
      check(stack.length>=2&&'+-*/'.includes(op),'program');
      const [c,d]=stack.pop(),[a,b]=stack.pop();
      let [n,k]=op==='+'?[a*d+b*c,b*d]:op==='-'?[a*d-b*c,b*d]:op==='*'?[a*c,b*d]:[a*d,b*c];
      if(!Number.isSafeInteger(n)||!Number.isSafeInteger(k)||n<0||k<=0||n>cap||k>cap)return null;
      // All summands are nonnegative; also bound each intermediate before subtraction.
      if((op==='+'||op==='-')&&(a*d>cap||b*c>cap))return null;
      stack.push([n,k]);
    }
  }
  check(stack.length===1,'arity');
  const [x,y]=stack[0];return x%y===0&&x>0?x/y:null;
}
function info(t){
  const obs=extract(t);if(!obs)return null;
  const {ops,events}=obs,row=ops.length+2;
  const col=events.reduce((s,e)=>init[e][s],0);
  const values=forms[row-4].map(f=>run(f,ops));
  const ref=init[row][col],fb=values[ref]===null?values.findIndex(v=>v!==null):ref;
  const plan=values.map((v,j)=>v===null?fb:j);
  return {row,col,ops,events,values,ref,plan};
}
function apply(x,k){
  if(!x)return null;
  const j=x.plan[k];return j===-1?null:x.values[j];
}
function read(x,W){return !x?null:apply(x,W[x.row][x.col])}
function refpick(x){
  if(!x)return null;
  const s=(x.events.at(-2)||0)*4+(x.events.at(-1)||0);
  return [ [0,1,2,2],[0,10,1,1],[4,5,3,3],[6,10,7,7] ][x.row-4][s%4];
}
check(good(init)&&forms.length===4&&forms.every(r=>r.length===16),'weights');
module.exports={init,forms,check,good,extract,run,info,apply,read,refpick};
