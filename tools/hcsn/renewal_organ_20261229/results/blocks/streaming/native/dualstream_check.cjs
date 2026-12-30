// Independent integer reachability audit. State encoded as 256*B + A.
function reach(k,d){
 let steps=0,initial=48*256+253,F=new Set([initial]),stats;
 const cnt=[];
 do{
  let next=new Set(F),rec=[];steps++;
  for(let v of [0,1])for(let b of [0,1]){
   let S=F,trigger=0;
   for(let t=0;t<5;t++){
    let q=v===1&&t===0,fire=t===k&&b===1,Y=new Set;
    let u=q?134:172,r=q?(fire?16:0):(fire?14:0),w=q?(fire?73:23):(fire?49:16);
    let x=q?(fire?70:166):(fire?116:196),y=q?(fire?62:89):(fire?46:59);
    if(fire)trigger++;
    for(let h of S){
     let B=h>>8,A=h&255;
     let n=Math.floor((u*B+r*A+127)/255)+w,m=Math.floor((x*A+127)/255)+y;
     for(let p=-d;p<=d;p++)for(let q=-d;q<=d;q++)
       Y.add((Math.min(255,Math.max(0,n+p))<<8)|Math.min(255,Math.max(0,m+q)))
    }
    S=Y
   }
   if(trigger!==b)throw Error('trigger');
   let low=255,high=0,thr=v?58:[55,57,61,67][k],bad=0;
   for(let h of S){
    next.add(h);low=Math.min(low,h>>8);high=Math.max(high,h>>8);
    if(Number((h>>8)>=thr)!==b)bad++;
   }
   rec.push({v,b,thr,low,high,bad,outputStates:S.size})
  }
  stats=rec;cnt.push(next.size);
  if(next.size===F.size)break;
  F=next;
 }while(steps<=65536);
 return {k,d,cumulativeStates:cnt,margins:stats}
}
function audit(){return [0,1].map(d=>[0,1,2,3].map(k=>reach(k,d)))}

// Stronger bound for an independent read-only observation of A.
function recoverA(k){
 const threshold=[231,226,218,206][k];
 let states=new Set([253]),ends;
 do{
   const next=new Set(states);ends=[[],[]];
   for(let bit of [0,1])for(let v of [0,1]){
     let S=states;
     for(let t=0;t<5;t++){
       const fire=t===k&&bit,alt=t===0&&v;
       const x=alt?(fire?70:166):(fire?116:196),y=alt?(fire?62:89):(fire?46:59);
       let u=new Set;
       for(let a of S)for(let r=-2;r<=2;r++)
        u.add(Math.max(0,Math.min(255,Math.floor((x*a+255*y+127)/255)+r)));
       S=u
     }
     ends[bit].push(...S);for(let a of S)next.add(a)
   }
   if(next.size===states.size)break;
   states=next
 }while(true);
 const minZero=Math.min(...ends[0]),maxOne=Math.max(...ends[1]);
 if(maxOne>threshold||minZero<=threshold)throw Error('unexpected A bound');
 return {k,threshold,minZero,maxOne,reachableA:states.size}
}
function old0(bits,f){
 let b=48,a=253,res=[],j=0;
 for(let bit of bits){
   for(let t=0;t<5;t++){
     const [db,da]=f(++j),fire=t===0&&bit===1;
     const sat=z=>Math.min(255,Math.max(0,z));
     b=sat(Math.floor((172*b+(fire?14*a:0)+127)/255)+(fire?49:16)+db);
     a=sat(Math.floor(((fire?116:196)*a+127)/255)+(fire?46:59)+da);
   }
   res.push([b,a])
 }
 return res
}
function report(){
 const r=audit(),two=old0([1],()=>[-2,-2]);
 if(two[0][0]!==54||r.flat().some(v=>v.margins.some(m=>m.bad)))throw Error('bound');
 const a=old0([1,1,1,0],()=>[0,-3]);
 const b=old0([0,0,0,1],j=>[j<=14?0:j===15?-2:-3,3]);
 if(a.at(-1).join()!=='50,232'||b.at(-1).join()!=='50,232')throw Error('collision');
 return {reachable:r,b_limit:two,alternative:[0,1,2,3].map(recoverA),ambiguous_at_three:[a,b]}
}
// Independent V8 arithmetic backend for this fixed HIA subset, not the native assembler.
function translate(text){
 const blocks={},used=new Set,lines=text.trim().split('\n');
 function guard(x,r){if(!x)throw Error('unexpected syntax '+r)}
 guard(lines.shift()==='hia-asm.v2 hepta.hia.program.v9 dualstream','header');
 guard(lines.shift()==='fn streamframe(a:readbuf,o:mutbuf) -> (u32) effects(read,write,trap) entry(entry)','entry');
 let name,src=[];
 function params(s){
  return s.split(',').map(p=>{
    let [v,t]=p.split(':');
    guard(/^[a-zA-Z]\w*$/.test(v)&&['i64','u64','u32','usize','readbuf','mutbuf','bool'].includes(t)&&!used.has(v),p);
    used.add(v);return v
  })
 }
 function unpack(t){
  let m=t.match(/^(\w+)\(([\w,]+)\)$/);guard(m,t);
  let arg=m[2].split(',');for(let v of arg)guard(blocks[name].live.has(v),v);
  return [m[1],arg]
 }
 for(let line of lines){
  let z=line.trim(),b=z.match(/^block (\w+)\((.*)\)$/);
  if(b){name=b[1];let p=params(b[2]==='*'?'a:readbuf,o:mutbuf':b[2]);
    blocks[name]={args:p,live:new Set(p),code:[]};continue}
  if(z==='end')break;
  let block=blocks[name],out=block.code;
  if(z.startsWith('ret(')){out.push('return '+unpack(z)[1][0]);continue}
  if(z.startsWith('branch ')||z.startsWith('jump ')){
    let t=z.split(' '),br=t[0]==='branch';
    if(br)guard(block.live.has(t[1]),t[1]);
    block.edge=(br?t.slice(2):t.slice(1)).map(unpack);block.flag=br?t[1]:null;continue
  }
  let [varname,expr]=z.split(' = '),v=varname==='_'?null:params(varname)[0],val;
  if(/^const \d+$/.test(expr))val=expr.slice(6);
  else{
    let m=expr.match(/^([\w.]+)\(([\w,]+)\)(?: \{"mode":"wrap"\})?$/);guard(m,z);
    const args=m[2].split(','),[a,b,c]=args;
    for(let t of args)guard(block.live.has(t),z);
    val=({'buffer.load.u64.le':'load('+a+','+b+')','buffer.store.u64.le':'store('+[a,b,c]+')',
      'int.cast':a,'int.add.checked':a+'+'+b,'int.sub.checked':a+'-'+b,
      'int.mul.checked':a+'*'+b,'int.div.checked':'Math.trunc('+a+'/'+b+')',
      'compare.eq':a+'==='+b,'compare.ge':a+'>='+b,'compare.lt':a+'<'+b,'compare.gt':a+'>'+b,
      'bool.and':a+'&&'+b,'select':a+'?'+b+':'+c})[m[1]];
    guard(val,z)
  }
  out.push((v?'const '+v+'=':'')+val+';');if(v)block.live.add(v)
 }
 for(let [id,bl] of Object.entries(blocks)){
   let edge=([dst,a])=>{
     guard(blocks[dst].args.length===a.length,dst);
     return 'stack=['+a+'];pc="'+dst+'";continue;'
   }
   let jump=bl.edge?(bl.flag?'if('+bl.flag+'){'+edge(bl.edge[0])+'}'+edge(bl.edge[1]):edge(bl.edge[0])):'';
   src.push('case "'+id+'":{const ['+bl.args+']=stack;'+bl.code.join('\n')+'\n'+jump+'}')
 }
 return new Function('input','output',
   'const load=(p,i)=>{if(i%8||i<0||i>=3880||p!==input)throw Error("bad load");return p[i/8]};'+
   'const store=(p,i,v)=>{if(i%8||i<0||i>=672||p!==output||!Number.isSafeInteger(v))throw Error("bad store");p[i/8]=v};'+
   'let pc="entry",stack=[input,output];for(let j=0;j<100;j++){switch(pc){'+src.join('\n')+'}}throw Error("no return")')
}
function verifyIR(text){
 const run=translate(text);
 let seed=343471;
 function next(){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed}
 const reports={};
 for(let task of ['old','new','alternate','noisy','raw']){
   let state=Array.from({length:40},()=>[48,253]),n=0,miss=0;
   const pairs=[0,0,0,0];let previous=-1;
   for(;n<1024;n++){
     const words=[n,(n*11+47)&1023,n^1023,(n+449)&1023],v=task==='old'?0:task==='new'?1:task==='alternate'?n%2:next()>>>31;
     if(previous!==-1)pairs[2*previous+v]++;previous=v;
     const input=[...words,v],o=Array(84),expected=[0,0,0,0];
     for(let i=0;i<40;i++){
       let [B,A]=state[i],k=Math.floor(i/10);
       if(task==='raw'){B=next()>>>24;A=next()>>>24}
       input.push(B,A);
       for(let t=0;t<5;t++){
         const alt=v&&t===0,fire=k===t&&((words[k]>>(i%10))&1);
         const [u,r,w,x,y]=alt?(fire?[134,16,73,70,62]:[134,0,23,166,89]):(fire?[172,14,49,116,46]:[172,0,16,196,59]);
         const step=()=>task==='noisy'||task==='raw'?next()%3-1:0;
         let d=step(),e=step();input.push(d,e);
         B=Math.max(0,Math.min(255,Math.floor((u*B+r*A+255*w+127)/255)+d));
         A=Math.max(0,Math.min(255,Math.floor((x*A+255*y+127)/255)+e));
       }
       state[i]=[B,A];expected.push(B,A);
       if(B>=(v?58:[55,57,61,67][k]))expected[k]|=1<<(i%10)
     }
     if(input.length!==485||run(input,o)!==0||expected.some((v,i)=>o[i]!==v))throw Error('IR mismatch');
     if(words.some((w,k)=>o[k]!==w))miss++
   }
   if(task!=='raw'&&miss)throw Error('bit mismatch');
   reports[task]={frames:n,pairs,miss}
 }
 return reports
}

function cross(text){return {calculus:report(),subset_emulator:verifyIR(text)}}

// Optional side readouts, preserving the original transition exactly.
function variants(src){
 const needle='on:bool = compare.ge(t4bclip,lth)';
 const one=src.replace('tailth:i64 = const 67','tailth:i64 = const 207')
   .replace('old0:i64 = const 55','old0:i64 = const 232')
   .replace('old1:i64 = const 57','old1:i64 = const 227')
   .replace('old2:i64 = const 61','old2:i64 = const 219')
   .replace('select(wed,newth,thr0)','select(wed,thr0,thr0)')
   .replace(needle,'on:bool = compare.lt(t4aclip,lth)');
 const pair=src.replace(needle,['gainfour:i64 = const 4',
   'border:i64 = const 707','timesfour:i64 = int.mul.checked(t4aclip,gainfour)',
   'testscore:i64 = int.sub.checked(timesfour,a0)',
   'on:bool = compare.lt(testscore,border)'].join('\n  '));
 return [src,one,pair]
}
function extrema(A,k,v,bit,d){
 for(let t=0;t<5;t++){
   const active=t===k&&bit,modified=t===0&&v;
   const x=modified?(active?70:166):(active?116:196);
   const y=modified?(active?62:89):(active?46:59);
   A=Math.max(0,Math.min(255,Math.floor((x*A+127)/255)+y+d))
 }
 return A
}
function envelope(k,d){
 let lo=253,hi=253,m;
 do{
   m=lo;
   for(let v of [0,1])for(let b of [0,1])lo=Math.min(lo,extrema(m,k,v,b,-d))
 }while(lo<m)
 do{
   m=hi;
   for(let v of [0,1])for(let b of [0,1])hi=Math.max(hi,extrema(m,k,v,b,d))
 }while(hi>m)
 let res=[];
 for(let v of [0,1]){
   let r=[];
   for(let A=lo;A<=hi;A++){
    let x=extrema(A,k,v,0,-d),y=extrema(A,k,v,1,d);
    r.push([x-y,A,x,y])
   }
   r.sort((a,b)=>a[0]-b[0]);
   res.push(r[0])
 }
 return [k,lo,hi,res]
}
function counter4(last,lastD){
 let B=48,A=253,trace=[];
 for(let [v,b,da,noise]of [[1,1,-2,0],[1,1,-4,0],[0,last,last?4:-4,lastD]]){
 for(let t=0;t<5;t++){
   let f=t===0&&b,h=t===0&&v;
   let [u,r,w,x,y]=h?(f?[134,16,73,70,62]:[134,0,23,166,89]):(f?[172,14,49,116,46]:[172,0,16,196,59]);
   B=Math.min(255,Math.max(0,Math.floor((u*B+r*A+255*w+127)/255)+(Array.isArray(noise)?noise[t]:noise)));
   A=Math.min(255,Math.max(0,Math.floor((x*A+255*y+127)/255)+da));
 }
 trace.push([B,A])
 }
 return trace
}
function proofPair(){
 const lanes=[];
 for(let k=0;k<4;k++){
   let [,lo,hi]=envelope(k,3),zeroMin=Infinity,oneMax=-Infinity;
   for(let a=lo;a<=hi;a++)for(let v of [0,1])for(let bit of [0,1]){
     const u=extrema(a,k,v,bit,-3),w=extrema(a,k,v,bit,3);
     if(u<lo||w>hi)throw Error('not invariant');
     if(bit)oneMax=Math.max(oneMax,4*w-a);else zeroMin=Math.min(zeroMin,4*u-a)
   }
   if(!(zeroMin>706&&oneMax<=706))throw Error('score')
   lanes.push({k,lo,hi,zeroMin,oneMax})
 }
 const t=counter4(0,[0,0,0,0,-1]),u=counter4(1,-4);
 if(JSON.stringify(t)!==JSON.stringify(u)||u.at(-1).join()!=='50,226')throw Error('witness');
 return {lanes,common_history_and_collision:t}
}
function runVariants(three){
 const kernels=three.map(translate);
 let seed=10133;const next=()=>seed=(Math.imul(seed,1664525)+1013904223)>>>0;
 const result=[];
 for(let d of [0,1,2,3,4])for(let push of ['uniform','fixed_sign']){
   let states=Array(40).fill([48,253]),miss=[0,0,0],frames=[0,0,0],flips=0,prev=0;
   for(let n=0;n<512;n++){
     const words=Array.from({length:4},()=>next()>>>22),v=next()>>>31;
     if(n&&prev!==v)flips++;prev=v;
     const input=[...words,v],answers=Array.from({length:3},()=>Array(84));
     for(let i=0;i<40;i++){
       input.push(...states[i]);const sign=(next()>>>31)?1:-1;
       for(let t=0;t<10;t++)input.push(push==='uniform'?(next()%(2*d+1))-d:d*sign)
     }
     for(let g=0;g<3;g++){
       const y=answers[g],base=answers[0];
       if(kernels[g](input,y)!==0||y.slice(4).some((s,i)=>s!==base[i+4]))throw Error('state drift');
       let err=0;
       for(let i=0;i<40;i++){
         const k=Math.floor(i/10),bit=(y[k]>>(i%10))&1;
         const B=y[4+2*i],A=y[5+2*i],a=states[i][1];
         const expected=g===0?B>=(v?58:[55,57,61,67][k]):g===1?A<=[231,226,218,206][k]:4*A-a<=706;
         if(bit!==Number(expected))throw Error('readout mismatch');
         err+=bit^((words[k]>>(i%10))&1)
       }
       miss[g]+=err;frames[g]+=Number(err>0)
     }
     states=states.map((_,i)=>answers[0].slice(4+2*i,6+2*i))
   }
   for(let g=0;g<3;g++)if(d<=g+1&&miss[g])throw Error('proof falsified')
   result.push({d,push,flips,frames:512,bitErrors:miss,frameErrors:frames})
 }
 return result
}
function full(src){
 let sources=variants(src);
 return {...cross(src),startEnd:proofPair(),replay:runVariants(sources)}
}

if(typeof module!=='undefined'&&typeof require!=='undefined'&&require.main===module){
 const text=require('./dualstream_gen.cjs')(),f=require('fs'),p=require('path');
 const pins=["f6de2650c1841280dcc09427e785b3736d6f05f051db6dd3cb0ab828281166b0","bd5384d6d7c00b83c25f279785e3a970217b5aa3b5c48660c792c0a46b04f3b3","41cbd27b51f7d3818e1afd7dcda04291f68e4e0e6e46410ba20f1a9517171388"];
 for(let [i,s]of variants(text).entries()){
   if(s!==f.readFileSync(p.join(__dirname,['dualstream.hepta','dualstream_a.hepta','dualstream_pair.hepta'][i]),'ascii')
      ||require('crypto').createHash('sha256').update(s).digest('hex')!==pins[i])throw Error('source identity')
 }
 console.log(JSON.stringify(full(text),null,1))
}
