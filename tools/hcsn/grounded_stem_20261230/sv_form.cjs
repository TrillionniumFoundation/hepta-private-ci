'use strict';
const {forms,init}=require('./sv_form.json');
const {check,extract,good}=require('./gsm_front.cjs');
const {norm}=require('./gsm_edit.cjs');
const cap=2147483647;
function split(t){
  const s=t.trim().split(/(?<=[.?!])\s+/);
  const Q=s.pop();return [s.join(' '),Q];
}
function algebra(w,ops) {
  const S=[],constants={1:[1,1],w:[7,1],y:[12,1],m:[60,1]};
  for(const x of w){
    if(/[abcde]/.test(x))S.push(ops[x.charCodeAt(0)-97]);
    else if(constants[x])S.push(constants[x]);
    else {
      check(S.length>=2&&'+~*/:'.includes(x),'program');
      const [c,d]=S.pop(),[a,b]=S.pop(),A=a*d,B=b*c;
      if(x!=='*'&&Math.max(A,B)>cap)return null;
      const [v,k]=x==='+'?[A+B,b*d]:x==='~'?[Math.abs(A-B),b*d]:
        x==='*'?[a*c,b*d]:x==='/'?[A,B]:[Math.max(A,B),Math.min(A,B)];
      if(v<0||v>cap||k<1||k>cap)return null;
      S.push([v,k]);
    }
  }
  check(S.length===1,'stack');
  const [v,k]=S[0];
  return v%k?null:v/k;
}
function body(b){
  if(/\b(?:left|rest|remained|remaining|more than|fewer|less than|more .{1,25}? than|total|altogether|of which|out of|in all|consists? of)\b/.test(b))return 3;
  if(/\b(?:each|every|per|at a rate|apiece|times|doubles?|twice|daily|weekly|equally|equal|pairs?|hourly)\b/.test(b))return 2;
  if(/\b(?:lost|gave|gives?|ate|eaten|distributed|used|donated|spen[td]s?|removed|took|sold|sent|dropped|broke|threw|paid|returned|borrowed|handed|stolen|disappeared|taken|ran away|away|lent|cut|leaves?|delivered|minus)\b/.test(b))return 1;
  return 0;
}
function ask(q,B){
  if(/\b(?:how (?:much|many) (?:more|less|fewer|taller|heavier|shorter|faster)|difference|fewer|than|left|remaining|remain(?:s|ed)?|rest|still need|change|additional|short of|how far apart|how long until|cost difference)\b/.test(q))return 1;
  if(/\b(?:each|per|average|equally|every|in one|for one|single|how many times|groups?|ratio|among|a day)\b/.test(q))return 3;
  if(/\b(?:originally|in the beginning|initially|start with|at first|before)\b/.test(q))return B===1||B===3?3:1;
  if(/\b(?:area|product|square|combined cost|in \d+|for \d+|after \d+|altogether each)\b/.test(q))return 2;
  if(B===2&&/\b(?:all|altogether|together|total|combined|overall)\b/.test(q))return 2;
  return 0;
}
function clean(t){
  return norm(t).replace(/\b(?:one of|each one|one day|one time|one more time|at one point|one morning|one evening)\b/g,' ').replace(/\b(?:a|one) pair of\b/g,' 2 ');
}
function plan(B,Q,mask='full'){
  if(mask==='body')Q='';
  if(mask==='digits')Q=(Q.match(/\d+(?:,\d{3})*(?:\.\d+)?(?:\/\d+|%)?/g)||[]).join(' ');
  const b=clean(B),q=clean(Q),o=extract(b+' '+q);
  if(!o)return null;
  const ops=o.ops,r=ops.length+2,e=body(b),f=mask==='literal'?0:ask(q,e),events=[e,f];
  const col=events.reduce((v,x)=>init[x][v],0);
  const single=r===4&&ops.every(p=>p[1]===1);
  const values=forms[r-4].map((w,i)=>single&&i>=4?null:algebra(w,ops));
  const k0=init[r][col];
  const fb=values[k0]===null?values.findIndex(v=>v!==null):k0;
  return {ops,row:r,col,events,values,fb};
}
const read=(x,k)=>!x?null:x.values[k]??(x.fb<0?null:x.values[x.fb]);
const vote=(x,w)=>x?read(x,w[x.row][x.col]):null;
check(good(init)&&forms.length===4&&forms.every(t=>t.length===16),'table');
module.exports={forms,init,norm,split,algebra,plan,read,vote,body,ask,check,good};
