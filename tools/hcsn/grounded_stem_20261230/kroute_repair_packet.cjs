'use strict';
// Optional physical-packet replay. No need to ship any of the matrix bytes with this code.
const fs=require('node:fs'), crypto=require('node:crypto');
const {codec,pack,unpack}=require('./kroute_repair.cjs');
const hash=x=>crypto.createHash('sha256').update(x).digest('hex');
const check=(ok,msg)=>{if(!ok)throw Error(msg)};
const equal=(a,b)=>a.length===b.length&&a.every((v,i)=>v===b[i]);
const pin='947b899f694c69112716ed8c2f5d47cdddf8f0c4fe5136d478eaed608f3c398f';
function audit(raw){
  check(hash(raw)===pin,'expected exact kroute packet');
  const obj=JSON.parse(raw);
  const initial=Buffer.from(obj.old,'base64'),patch=Buffer.from(obj.patch,'base64');
  const updated=new Uint8Array(initial);
  for(let i=0;i<42;i+=14){
    const id=patch[i]+256*patch[i+1];
    updated.set(patch.subarray(i+2,i+14),12*(id-1));
  }
  const summary={packet:pin,layouts:[]};
  for(const m of [0,1,2]){
    const c=codec(m),result={omitted:m,rows:0,bytes:m===2?12:13,prefix:m===0,hashes:[],
                              single:0,double:0,wrong:0,noncanonical:0};
    for(const input of [initial,updated]){
      const exact=new Uint8Array(1017*result.bytes);
      for(let id=1;id<=1017;id++){
        const b=input.subarray(12*id-12,12*id);
        const original=unpack(b,2); // Same 27-digit framing, with the original address still in place.
        const out=c.encode(original),clean=c.decode(out,id);
        check(clean.fixed===0&&equal(clean.row,original),'clean row');
        if(m===0)check(equal(out.subarray(0,12),b),'changed legacy bytes');
        exact.set(out,(id-1)*out.length);
        check(!c.decode(out,id%1017+1),'wrong address');
        result.wrong++;result.rows++;
        const code=unpack(out,m);
        for(let i=0;i<code.length;i++){
          const v=code.slice(),j=(i+1)%v.length;
          v[i]=(v[i]+1+(id+i)%10)%11;
          const reply=c.decode(pack(v,m),id);
          check(reply&&reply.fixed===i+1&&equal(reply.row,original),'repair');
          result.single++;
          v[j]=(v[j]+1+(id+3*j)%10)%11;
          check(!c.decode(pack(v,m),id),'double');
          result.double++;
        }
      }
      result.hashes.push(hash(exact));
    }
    function refuse(b){
      try{c.decode(b,1)}catch(e){
        check(['framing','noncanonical word','noncanonical trailer'].includes(e.message),'unexpected');
        result.noncanonical++;
        return;
      }
      throw Error('bad packing accepted');
    }
    refuse(new Uint8Array(result.bytes-1));
    refuse(new Uint8Array(result.bytes+1));
    refuse(new Uint8Array(result.bytes).fill(255));
    if(m!==2)for(let t=m===0?121:11;t<=255;t++){
      const b=new Uint8Array(13);b[12]=t;refuse(b);
    }
    check(result.rows===2034&&result.single===result.double&&result.single===2034*(29-m),'count');
    summary.layouts.push(result);
  }
  return summary;
}
module.exports={audit};
if(require.main===module){
  check(process.argv.length===3,'pass the exact kroute packet.json');
  console.log(JSON.stringify(audit(fs.readFileSync(process.argv[2],'utf8')),null,2));
}
