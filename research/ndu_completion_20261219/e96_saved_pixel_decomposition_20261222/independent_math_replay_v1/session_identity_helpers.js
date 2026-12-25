
function un(x){for(let i=0;i<6;i++){if(x?.files||x?.data_base64||x?.size!==undefined)return x;if(x?.structuredContent){x=x.structuredContent;continue;}const t=x?.content?.find(c=>c.type==="text");if(t){try{x=JSON.parse(t.text);continue;}catch{return x;}}return x;}return x;}
function need(ok,name){if(!ok)throw Error(name);}
function b64bytes(s){
 const abc="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
 need(typeof s==="string"&&s.length%4===0,"base64_shape");
 const n=s.length/4*3-(s.endsWith("==")?2:s.endsWith("=")?1:0),out=new Uint8Array(n);
 let k=0;
 for(let i=0;i<s.length;i+=4){const a=abc.indexOf(s[i]),b=abc.indexOf(s[i+1]),c=s[i+2]==="="?0:abc.indexOf(s[i+2]),d=s[i+3]==="="?0:abc.indexOf(s[i+3]);need(a>=0&&b>=0&&c>=0&&d>=0,"base64_digit");const v=(a<<18)|(b<<12)|(c<<6)|d;if(k<n)out[k++]=(v>>>16)&255;if(k<n)out[k++]=(v>>>8)&255;if(k<n)out[k++]=v&255;}
 return out;
}
function utf8(s){const out=[];for(const c of s){const x=c.codePointAt(0);if(x<128)out.push(x);else if(x<2048)out.push(192|(x>>>6),128|(x&63));else if(x<65536)out.push(224|(x>>>12),128|((x>>>6)&63),128|(x&63));else out.push(240|(x>>>18),128|((x>>>12)&63),128|((x>>>6)&63),128|(x&63));}return Uint8Array.from(out);}
function utf8text(b,start=0,end=b.length){
 let s="",a=[];for(let i=start;i<end;){let x=b[i++],v;
 if(x<128)v=x;
 else{let n,min;if((x&224)===192){n=1;v=x&31;min=128;}else if((x&240)===224){n=2;v=x&15;min=2048;}else if((x&248)===240){n=3;v=x&7;min=65536;}else throw Error("utf8_lead");need(i+n<=end,"utf8_complete");for(let j=0;j<n;j++){x=b[i++];need((x&192)===128,"utf8_continuation");v=(v<<6)|(x&63);}need(v>=min&&v<=1114111&&!(v>=55296&&v<=57343),"utf8_scalar");}
 a.push(String.fromCodePoint(v));if(a.length>=4096){s+=a.join("");a=[];}}
 return s+a.join("");
}
function sha256(b){
 const K=new Uint32Array([0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2]);
 const h=new Uint32Array([0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]),w=new Uint32Array(64),rr=(v,n)=>(v>>>n)|(v<<(32-n));
 function block(a,o){for(let i=0;i<16;i++)w[i]=((a[o+4*i]<<24)|(a[o+4*i+1]<<16)|(a[o+4*i+2]<<8)|a[o+4*i+3])>>>0;
 for(let i=16;i<64;i++){let x=w[i-15],y=w[i-2];w[i]=(w[i-16]+(rr(x,7)^rr(x,18)^(x>>>3))+w[i-7]+(rr(y,17)^rr(y,19)^(y>>>10)))>>>0;}
 let [a0,b0,c0,d0,e0,f0,g0,h0]=h;
 for(let i=0;i<64;i++){const t1=(h0+(rr(e0,6)^rr(e0,11)^rr(e0,25))+((e0&f0)^(~e0&g0))+K[i]+w[i])>>>0,t2=((rr(a0,2)^rr(a0,13)^rr(a0,22))+((a0&b0)^(a0&c0)^(b0&c0)))>>>0;h0=g0;g0=f0;f0=e0;e0=(d0+t1)>>>0;d0=c0;c0=b0;b0=a0;a0=(t1+t2)>>>0;}
 for(const [i,v]of[a0,b0,c0,d0,e0,f0,g0,h0].entries())h[i]=(h[i]+v)>>>0;
 }
 let o=0;for(;o+64<=b.length;o+=64)block(b,o);
 const rest=b.length-o,t=new Uint8Array(rest<56?64:128);t.set(b.subarray(o));t[rest]=128;
 const high=Math.floor(b.length/536870912),low=(b.length*8)>>>0,j=t.length-8;
 t[j]=(high>>>24)&255;t[j+1]=(high>>>16)&255;t[j+2]=(high>>>8)&255;t[j+3]=high&255;t[j+4]=(low>>>24)&255;t[j+5]=(low>>>16)&255;t[j+6]=(low>>>8)&255;t[j+7]=low&255;
 block(t,0);if(t.length===128)block(t,64);
 return Array.from(h,v=>v.toString(16).padStart(8,"0")).join("");
}
function losslessJSON(b){
 let p=0,unsafe=0,decimals=0,integers=0,objects=0,arrays=0;
 const ws=()=>{while(p<b.length&&(b[p]===32||b[p]===10||b[p]===13||b[p]===9))p++;};
 function str(){const start=p++;while(p<b.length){const c=b[p++];if(c===34)return JSON.parse(utf8text(b,start,p));if(c===92){need(p<b.length,"json_escape");p++;}else need(c>=32,"json_string_control");}throw Error("json_string_end");}
 function value(depth=0){need(depth<64,"json_depth");ws();const c=b[p];
 if(c===34)return str();
 if(c===123){objects++;p++;const o={};ws();if(b[p]===125){p++;return o;}while(true){ws();need(b[p]===34,"json_object_key");const k=str();need(!Object.prototype.hasOwnProperty.call(o,k),"json_duplicate_key");ws();need(b[p++]===58,"json_colon");Object.defineProperty(o,k,{value:value(depth+1),enumerable:true,writable:true,configurable:true});ws();const next=b[p++];if(next===125)return o;need(next===44,"json_object_separator");}}
 if(c===91){arrays++;p++;const a=[];ws();if(b[p]===93){p++;return a;}while(true){a.push(value(depth+1));ws();const next=b[p++];if(next===93)return a;need(next===44,"json_array_separator");}}
 if(c===116||c===102||c===110){const word=c===116?"true":c===102?"false":"null";for(let i=0;i<word.length;i++)need(b[p++]===word.charCodeAt(i),"json_literal");return word==="true"?true:word==="false"?false:null;}
 const start=p;while(p<b.length&&"-+0123456789.eE".includes(String.fromCharCode(b[p])))p++;
 const tok=utf8text(b,start,p);need(/^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?$/.test(tok),"json_number");
 if(!/[.eE]/.test(tok)){integers++;const big=BigInt(tok);if(big<=9007199254740991n&&big>=-9007199254740991n)return Number(big);unsafe++;return {$integer:tok};}
 decimals++;return {$decimal:tok};
 }
 const result=value();ws();need(p===b.length,"json_full_input");return {value:result,stats:{integers,unsafe_integers:unsafe,decimals,objects,arrays,bytes:b.length}};
}
function eq(a,b){if(a===b)return true;if(a===null||b===null||typeof a!==typeof b||typeof a!=="object")return false;if(Array.isArray(a)!==Array.isArray(b))return false;const ka=Object.keys(a).sort(),kb=Object.keys(b).sort();if(ka.length!==kb.length||ka.some((k,i)=>k!==kb[i]))return false;return ka.every(k=>eq(a[k],b[k]));}
