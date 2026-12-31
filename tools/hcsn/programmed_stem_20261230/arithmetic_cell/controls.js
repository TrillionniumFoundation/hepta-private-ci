// Independent controls only. Never imported by arithmetic.js.
import {routeColumns} from "./arithmetic.js";
const f=Math.fround, digits="0123456789", names=["add","sub","mul"];
function examples(op){
  const samples=[];
  for(const x of digits)for(const c of op==="mul"?digits:"01")for(const y of digits){
    const z=op==="add"?Number(x)+Number(y)+Number(c):
      op==="sub"?Number(x)-Number(y)-Number(c):Number(x)*Number(y)+Number(c);
    const high=op==="sub"?Number(z<0):Math.trunc(z/10);
    samples.push([x,y,c,((z%10+10)%10)|(high<<4)]);
  }
  return samples;
}
function allowed(op,x,y,c){
  const scalar=s=>typeof s==="string"&&s.length===1&&digits.includes(s);
  return names.includes(op)&&scalar(x)&&scalar(y)&&scalar(c)&&(op==="mul"||"01".includes(c));
}
function unpack(code,minMargin){
  const digit=digits[code&15],carry=digits[code>>>4];
  return digit&&carry?{digit,carry,minMargin}:null;
}
function arm(digit,bytes){
  return {digit,bytes,run:(op,x,y)=>routeColumns(digit,op,x,y)};
}
export function tableArm(){
  const table={};
  for(const kind of names)table[kind]=Uint8Array.from(examples(kind),r=>r[3]);
  function digit(op,x,y,c="0"){
    if(!allowed(op,x,y,c))return null;
    const index=(digits.indexOf(x)*(op==="mul"?10:2)+digits.indexOf(c))*10+digits.indexOf(y);
    return unpack(table[op][index],1);
  }
  return arm(digit,names.reduce((n,k)=>n+table[k].byteLength,0));
}
// Encoded examples are KV tokens placed before the current request token.
// Only the causal final row is needed. Its own key and value are zero.
// No key contains any target, and no example is selected by its output.
function bipolar(x,y,c){
  const vector=new Float32Array(12);
  let k=0;
  for(const ch of [x,y,c]){
    const n=digits.indexOf(ch);
    for(let i=0;i<4;i++)vector[k++]=(n&(1<<i))?1:-1;
  }
  return vector;
}
export function attentionArm(){
  const memory={};
  let bytes=0;
  for(const kind of names){
    const rows=examples(kind),m=rows.length,d=kind==="mul"?8:5;
    const keys=new Float32Array(m*12),values=new Float32Array(m*d);
    rows.forEach(([x,y,c,code],a)=>{
      keys.set(bipolar(x,y,c),a*12);
      for(let j=0;j<d;j++)values[a*d+j]=(code&(1<<j))?1:-1;
    });
    memory[kind]={m,d,keys,values};
    bytes+=keys.byteLength+values.byteLength;
  }
  const magnitude=f(Math.sqrt(12)*Math.log(128)),normal=f(1/Math.sqrt(12));
  function digit(op,x,y,c="0"){
    if(!allowed(op,x,y,c))return null;
    const {m,d,keys,values}=memory[op];
    const q=bipolar(x,y,c),scores=new Float32Array(m+1);
    for(let j=0;j<12;j++)q[j]=f(q[j]*magnitude);
    let max=0;
    for(let i=0;i<m;i++){
      let dot=0;
      for(let j=0;j<12;j++)dot=f(dot+f(q[j]*keys[12*i+j]));
      scores[i]=f(dot*normal);
      max=Math.max(max,scores[i]);
    }
    let total=0;
    for(let i=0;i<=m;i++){
      scores[i]=f(Math.exp(f(scores[i]-max)));
      total=f(total+scores[i]);
    }
    const out=new Float32Array(d);
    for(let i=0;i<m;i++){
      const a=f(scores[i]/total);
      for(let j=0;j<d;j++)out[j]=f(out[j]+f(a*values[i*d+j]));
    }
    let code=0,min=Infinity;
    for(let j=0;j<d;j++){
      if(!Number.isFinite(out[j])||Math.abs(out[j])<.5)return null;
      min=Math.min(min,Math.abs(out[j]));
      if(out[j]>0)code|=1<<j;
    }
    return unpack(code,min);
  }
  return arm(digit,bytes);
}
