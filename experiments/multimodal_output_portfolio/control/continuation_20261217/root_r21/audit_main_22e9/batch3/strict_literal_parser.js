function parsePythonLiteral(text){
 let i=0;const fail=m=>{throw Error(m+" at "+i);},space=()=>{while(/\s/.test(text[i]??"")&&i<text.length)i++;};
 function string(){
  const quote=text[i++];let out="";
  while(i<text.length){
   let c=text[i++];if(c===quote)return out;if(c!=="\\"){out+=c;continue;}
   c=text[i++];const simple={"\\":"\\","'":"'",'"':'"',n:"\n",r:"\r",t:"\t",b:"\b",f:"\f",v:"\v",a:"\x07"};
   if(Object.hasOwn(simple,c)){out+=simple[c];continue;}
   if(["x","u","U"].includes(c)){const n={x:2,u:4,U:8}[c],h=text.slice(i,i+n);if(!new RegExp("^[0-9a-fA-F]{"+n+"}$").test(h))fail("hex escape");out+=String.fromCodePoint(parseInt(h,16));i+=n;continue;}
   if(/[0-7]/.test(c)){let h=c;while(h.length<3&&/[0-7]/.test(text[i]??""))h+=text[i++];out+=String.fromCharCode(parseInt(h,8));continue;}
   fail("unsupported escape");
  }fail("unterminated string");
 }
 function value(){
  space();const c=text[i];
  if(c==="'"||c==='"')return string();
  if(c==="{"||c==="["||c==="("){
   i++;const close={"{":"}","[":"]","(":")"}[c],out=c==="{"?Object.create(null):[];space();
   if(text[i]===close){i++;return out;}
   while(true){
    const first=value();if(c==="{"){space();if(text[i++]!==":")fail("dict colon");if(typeof first!=="string"||Object.hasOwn(out,first))fail("unique string key");out[first]=value();}else out.push(first);
    space();if(text[i]===close){i++;return out;}if(text[i++]!==",")fail("separator");space();if(text[i]===close){i++;return out;}
   }
  }
  for(const [word,ans]of[["True",true],["False",false],["None",null]])if(text.startsWith(word,i)){i+=word.length;return ans;}
  const m=/^[+-]?(?:0[xX][0-9a-fA-F]+|(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?)/.exec(text.slice(i));
  if(!m)fail("literal token");i+=m[0].length;const n=Number(m[0]);if(!Number.isFinite(n))fail("finite number");return n;
 }
 const answer=value();space();if(i!==text.length)fail("trailing input");return answer;
}
