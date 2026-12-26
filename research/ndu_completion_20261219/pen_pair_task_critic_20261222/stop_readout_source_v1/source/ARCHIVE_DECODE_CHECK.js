function decodeOriginalArchive(base64, expectedMembers) {
 const need=(v,s)=>{if(!v)throw Error(s);};
 const a="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/", q=base64.replace(/\s/g,"");
 need(q.length%4===0 && /^[A-Za-z0-9+/]*={0,2}$/.test(q),"base64");
 const pad=q.endsWith("==")?2:q.endsWith("=")?1:0;
 const raw=new Uint8Array(q.length/4*3-pad); let w=0;
 for(let i=0;i<q.length;i+=4){let v=0; for(let j=0;j<4;j++)v=(v<<6)|(q[i+j]==="="?0:a.indexOf(q[i+j])); for(let j=2;j>=0;j--)if(w<raw.length)raw[w++]=(v>>>(8*j))&255;}
 const sha=new Function("return ("+load("sha256_src")+")")();
 need(raw.length===3269518 && sha(raw)==="cc64a7c6ecd8b16809f4ef7a9f5d476caa2260d21b7a6c4272ef64996164cf02","gzip_full_pin");
 need(raw[0]===31&&raw[1]===139&&raw[2]===8&&raw[3]===0,"fixed_gzip_header");
 const little=(p)=>((raw[p]|raw[p+1]<<8|raw[p+2]<<16|raw[p+3]<<24)>>>0);
 need(little(raw.length-4)===19599360,"gzip_size");
 let bit=80, gas=0, blocks=0, out=new Uint8Array(19599360), at=0;
 function read(n){need(n>=0&&n<=16&&bit+n<=(raw.length-8)*8,"compressed_bounds");let v=0,s=0;while(n){let k=Math.min(n,8-(bit&7));v|=((raw[bit>>>3]>>>(bit&7))&((1<<k)-1))<<s;bit+=k;s+=k;n-=k;}return v;}
 function tree(lens){const counts=Array(16).fill(0),next=Array(16).fill(0),t=Array.from({length:16},()=>new Map());let max=0;for(const n of lens){need(Number.isInteger(n)&&n>=0&&n<=15,"code_length");if(n){counts[n]++;max=Math.max(max,n);}}
  let code=0,left=1;for(let n=1;n<=15;n++){left=left*2-counts[n];need(left>=0,"oversubscribed");code=(code+counts[n-1])*2;next[n]=code;}
  lens.forEach((n,i)=>{if(n){let c=next[n]++,r=0;for(let b=0;b<n;b++){r=(r<<1)|(c&1);c>>>=1;}t[n].set(r,i);}});return {t,max};}
 function sym(t){let c=0;for(let n=1;n<=t.max;n++){need(++gas<=80000000,"decode_gas");c|=read(1)<<(n-1);const z=t.t[n].get(c);if(z!==undefined)return z;}throw Error("invalid_huffman");}
 const LB=[3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,35,43,51,59,67,83,99,115,131,163,195,227,258];
 const LE=[0,0,0,0,0,0,0,0,1,1,1,1,2,2,2,2,3,3,3,3,4,4,4,4,5,5,5,5,0];
 const DB=[1,2,3,4,5,7,9,13,17,25,33,49,65,97,129,193,257,385,513,769,1025,1537,2049,3073,4097,6145,8193,12289,16385,24577];
 const DE=[0,0,0,0,1,1,2,2,3,3,4,4,5,5,6,6,7,7,8,8,9,9,10,10,11,11,12,12,13,13];
 let final=0;while(!final){need(++blocks<=65536,"block_cap");final=read(1);const type=read(2);if(type===0){bit=(bit+7)&~7;const n=read(16),inv=read(16);need((n^inv)===65535&&at+n<=out.length,"stored_length");for(let i=0;i<n;i++)out[at++]=read(8);continue;}
  need(type!==3,"reserved_block");let lit,dist;if(type===1){lit=tree(Array.from({length:288},(_,i)=>i<144?8:i<256?9:i<280?7:8));dist=tree(Array(32).fill(5));}
  else {const nl=read(5)+257,nd=read(5)+1,nc=read(4)+4;need(nl<=286,"literal_cap");const order=[16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15],cl=Array(19).fill(0);for(let i=0;i<nc;i++)cl[order[i]]=read(3);const ct=tree(cl),ls=[];while(ls.length<nl+nd){const s=sym(ct);if(s<16)ls.push(s);else{let n,v;if(s===16){need(ls.length>0,"repeat_previous");n=read(2)+3;v=ls[ls.length-1];}else if(s===17){n=read(3)+3;v=0;}else{need(s===18,"repeat_symbol");n=read(7)+11;v=0;}need(ls.length+n<=nl+nd,"repeat_bounds");for(let j=0;j<n;j++)ls.push(v);}}need(ls[256]>0,"end_code");lit=tree(ls.slice(0,nl));dist=tree(ls.slice(nl));}
  while(true){const s=sym(lit);if(s===256)break;if(s<256){need(at<out.length,"output_cap");out[at++]=s;}else{need(s>=257&&s<=285,"length_symbol");const k=s-257,len=LB[k]+read(LE[k]),d=sym(dist);need(d<30,"distance_symbol");const off=DB[d]+read(DE[d]);need(off<=at&&at+len<=out.length,"copy_bounds");for(let j=0;j<len;j++){out[at]=out[at-off];at++;}}}
 }
 need(at===out.length&&Math.ceil(bit/8)===raw.length-8,"exact_deflate_consumption");
 const crcT=Array.from({length:256},(_,n)=>{let c=n;for(let i=0;i<8;i++)c=c&1?0xedb88320^(c>>>1):c>>>1;return c>>>0;});let crc=0xffffffff;for(const b of out)crc=crcT[(crc^b)&255]^(crc>>>8);crc=(crc^0xffffffff)>>>0;
 need(crc===little(raw.length-8),"gzip_crc");need(sha(out)==="5357ef12ab767ec1df2197571cbcc24375cfab5fbfca8065f4a1f446bf6f5431","tar_full_pin");
 const str=b=>{let s="";for(let i=0;i<b.length;i+=8192)s+=String.fromCharCode(...b.subarray(i,Math.min(i+8192,b.length)));return s;};
 const field=(p,n)=>str(out.subarray(p,p+n)).replace(/\0.*$/s,"");
 const oct=(p,n)=>{const s=field(p,n).trim();need(/^[0-7]*$/.test(s),"tar_octal");return s?parseInt(s,8):0;};
 let p=0;const seen={},entries=[];while(p+512<=out.length){if(out.subarray(p,p+512).every(x=>x===0))break;let checksum=0;for(let i=0;i<512;i++)checksum+=i>=148&&i<156?32:out[p+i];need(checksum===oct(p+148,8),"tar_header_checksum");const name=field(p,100),prefix=field(p+345,155),size=oct(p+124,12);need(prefix===""&&name.length>0&&!name.startsWith("/")&&!name.split("/").includes("..")&&!seen[name]&&(out[p+156]===48||out[p+156]===0),"plain_unique_member");need(oct(p+100,8)===384&&oct(p+108,8)===0&&oct(p+116,8)===0&&oct(p+136,12)===0,"fixed_tar_metadata");const b=out.subarray(p+512,p+512+size),want=expectedMembers[name];need(want&&b.length===size&&want.bytes===size&&sha(b)===want.sha256,"member_pin:"+name);seen[name]=true;entries.push({name,bytes:size,sha256:want.sha256});store("pen_readout_v1_archive_member_"+name,{...want,content:name.endsWith(".bin")?null:str(b),hex:name.endsWith(".bin")?Array.from(b,x=>x.toString(16).padStart(2,"0")).join(""):null});p+=512+Math.ceil(size/512)*512;}
 need(entries.length===40&&Object.keys(expectedMembers).length===40&&out.subarray(p).every(x=>x===0),"exact_40_tar_members");
 return {gzip_bytes:raw.length,gzip_sha256:sha(raw),tar_bytes:out.length,tar_sha256:sha(out),blocks,huffman_bit_steps:gas,crc32:crc.toString(16).padStart(8,"0"),entries,model_calls:0,fit_calls:0,exp_calls:0};
}
