'use strict';
// Independent symbol-table decoder + byte round-trip. Does not execute the HIA VM.
const fs=require('node:fs');
const {createHash}=require('node:crypto');
const {oldRow,codec,pack,unpack}=require('./kroute_repair.cjs');
const ensure=(ok,label)=>{if(!ok)throw Error(label)};
const same=(x,y)=>{
  if(x===y)return true;
  if(x===null||y===null||typeof x!=='object'||typeof y!=='object'||Array.isArray(x)!==Array.isArray(y))return false;
  const keys=Object.keys(x);
  return keys.length===Object.keys(y).length&&keys.every(k=>Object.hasOwn(y,k)&&same(x[k],y[k]));
};
const channel=codec(0);
const send=(a,edges)=>unpack(channel.encode(oldRow(a,edges)),0);
const words=[0,11,121,1017,1023,22,540];
const address=541,base=send(address,words);
const zero=Array(7).fill(0),z=send(1,zero);
function reference([id,...wire]){
  ensure(wire.length===29&&[id,...wire].every(Number.isSafeInteger),'input');
  if(id<1||id>1017||wire.some(d=>d<0||d>10))return null;
  const hit=channel.decode(pack(wire,0),id);
  if(!hit)return null;
  const {fixed,row}=hit;
  const data=unpack(channel.encode(row),0);
  const delta=fixed?(11+data[fixed-1]-wire[fixed-1])%11:0;
  ensure(data.every((x,i)=>x===(wire[i]+(i+1===fixed?delta:0))%11),'reconstruct');
  const unpack3=i=>data[i]+11*data[i+1]+121*data[i+2];
  ensure(unpack3(0)===id&&(!fixed||delta),'address / delta');
  return [fixed,delta,...Array.from({length:7},(_,i)=>unpack3(3*i+3))];
}
function change(xs,...pairs){
  const r=xs.slice();
  for(const [i,a] of pairs)r[i]=(r[i]+a+11)%11;
  return r;
}
function* rows(full){
  yield ['clean',[address,...base],[0,0,...words],420];
  for(let i=0;i<29;i++)for(let a=1;a<=10;a++)
    yield ['single',[address,...change(base,[i,a])],[i+1,11-a,...words],420];
  const list=[];
  for(let i=0;i<29;i++)for(let j=i+1;j<29;j++)list.push([i,j]);
  for(let n=0;n<(full?40600:200);n++){
    const id=full?n:(3911*n+17)%40600;
    const [i,j]=list[Math.floor(id/100)],a=1+Math.floor(id/10)%10,b=1+id%10;
    yield ['double',[address,...change(base,[i,a],[j,b])],null,282];
  }
}
function illegal(edge){
  // Form a parity-valid row deliberately outside the edge vocabulary.
  const digits=z.slice(0,24);
  for(let k=0;k<3;k++)digits[3+k]=Math.floor(edge/11**k)%11;
  const weighted=fn=>digits.reduce((v,d,j)=>v+d*fn((j+1)%11,Math.floor((j+1)/11)),0)%11;
  return [...digits,weighted(()=>1),weighted(x=>x),weighted((x,y)=>y),
          weighted((x,y)=>x*x+y*y),weighted((x,y)=>x+y)];
}
function* controls(){
  yield ['zero',[1,...z],[0,0,...zero],420];
  for(const i of [0,10,21,24,25,26,27,28])
    yield ['zero_repair',[1,...change(z,[i,-1])],[i+1,1,...zero],420];
  for(const a of [0,2,1018])yield ['address',[a,...z],null,a===2?420:126];
  for(const i of [0,23,24,27,28])for(const v of [-1,11]){
    const c=z.slice();c[i]=v;
    yield ['invalid_digit',[1,...c],null,126];
  }
  for(let edge=1018;edge<=1022;edge++)yield ['invalid_edge',[1,...illegal(edge)],null,420];
  yield ['three_error_limit',[1,...change(z,[3,1],[4,9],[5,1])],[28,2,221,...zero.slice(1)],420];
}
function check(it,probe){
  const result={calls:0,returned:0,traps:0,ticks:0,by:{},histogram:{}};
  const digest=createHash('sha256');
  for(const [tag,args,expected,steps] of it){
    const got=reference(args);
    ensure(same(got,expected),tag+' table at '+result.calls);
    if(probe)ensure(same(probe(args),[got,steps]),tag+' probe at '+result.calls);
    result.by[tag]=(result.by[tag]||0)+1;
    result.histogram[steps]=(result.histogram[steps]||0)+1;
    result.calls++;
    result[got===null?'traps':'returned']++;
    result.ticks+=steps;
    digest.update(JSON.stringify([args,got])+'\n');
  }
  return {...result,digest:digest.digest('hex')};
}
function goldens(probe){
  return {schema:'kroute.hia.reference.v1',example:[address,...base],
    program:'6ceb4e600ce0332e87dccf8f0cd374fbc69f8ebda1d760b833416ce914e4e424',
    graph_bytes:42018,ops:{entry:123,inspect:155,read:137,done:0,bad:0},
    limit:700,manifest:'36bd0fbede185258591a3f4e38038729dd88c084b7f0074f9b0cdfcba8a7ba48',
    pilot:check(rows(false),probe),full:check(rows(true),probe),controls:check(controls(),probe)};
}
function verify(receipt,book){
  const {program,graph_bytes,ops,limit,manifest,controls}=book;
  const {loaded}=receipt;
  ensure(Number.isInteger(loaded)&&loaded>=3&&loaded<=26,'module count');
  const key=Object.hasOwn(receipt,'pilot')?'pilot':'full';
  ensure(same(receipt,{schema:'kroute.hia.v1',program,graph_bytes,ops,limit,manifest,
                       controls,loaded,[key]:book[key]}),'receipt');
  return key;
}
// Re-run the pinned scalar graph in JS for inspection. This has no VM authority.
function scalar(raw,book){
  ensure(raw.length===book.graph_bytes&&
         createHash('sha256').update(raw).digest('hex')===book.program,'graph digest');
  const graph=JSON.parse(raw);
  const blocks=graph.functions[0].blocks;
  const operations={
    'const':(a,b,c,v)=>v,
    'compare.ge':(a,b)=>a>=b, 'compare.eq':(a,b)=>a===b,
    'bool.and':(a,b)=>a&&b, 'bool.or':(a,b)=>a||b, 'bool.not':a=>!a,
    'int.add.checked':(a,b)=>a+b, 'int.sub.checked':(a,b)=>a-b,
    'int.mul.checked':(a,b)=>a*b, 'int.div.checked':(a,b)=>Math.trunc(a/b),
    'int.rem.checked':(a,b)=>a%b, 'select':(flag,a,b)=>flag?a:b
  };
  return args=>{
    let steps=1,values=args;
    for(const b of blocks){
      const vars=Object.create(null);
      b.params.forEach((p,i)=>{vars[p.name]=values[i]});
      for(const inst of b.ops){
        const [x,y,z]=inst.args;
        const v=operations[inst.op](vars[x],vars[y],vars[z],inst.attrs.value);
        const slot=inst.out[0];
        ensure(slot.type==='i64'?Number.isSafeInteger(v):typeof v==='boolean','numeric range');
        vars[slot.name]=v;
      }
      steps+=b.ops.length+1;
      const t=b.term;
      if(t.op==='ret')return [t.values.map(n=>vars[n]),steps];
      ensure(t.op==='branch'&&t.else.target==='bad','control flow');
      if(!vars[t.cond])return [null,steps+1];
      values=t.then.args.map(n=>vars[n]);
    }
    throw Error('missing return');
  };
}
module.exports={reference,rows,controls,goldens,verify,scalar};
if(require.main===module){
  const arg=process.argv[2];
  ensure(process.argv.length===(arg==='--graph'?4:3),'--goldens | --graph FILE | receipt.json');
  const probe=arg==='--graph'?scalar(fs.readFileSync(process.argv[3],'utf8'),
                                     require('./kroute_hia_goldens.json')):null;
  const book=goldens(probe);
  if(arg==='--goldens')console.log(JSON.stringify(book,null,2));
  else{
    ensure(same(book,require('./kroute_hia_goldens.json')),'goldens');
    if(probe)console.log(JSON.stringify({verified:'js_scalar_only',program:book.program,full:book.full,
                                         pilot:book.pilot,controls:book.controls}));
    else{
      const key=verify(JSON.parse(fs.readFileSync(arg,'utf8')),book);
      console.log(JSON.stringify({verified:key,counts:book[key],controls:book.controls}));
    }
  }
}
