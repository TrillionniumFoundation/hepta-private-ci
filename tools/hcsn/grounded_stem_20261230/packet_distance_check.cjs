'use strict';
const {T,encode,encodeWire,decode,decodeWire,take}=require('./packet_distance.cjs');
const check=(x,m)=>{if(!x)throw Error(m);};
const eq=(a,b)=>a.length===b.length&&a.every((x,i)=>x===b[i]);
// Independent bit expression for the two feedback positions.
function shift(v) {
  const [a,b,c,d,e]=[1,2,4,8,16].map(k=>Math.floor(v/k)%2);
  return e+2*a+4*((b+e)%2)+8*c+16*d;
}
function distances(){
  const words=Array.from({length:1024},(_,id)=>{
    const a=id%32,b=Math.floor(id/32);
    const c=[a,b,a^b,a^shift(b),a^shift(shift(b))];
    if(id&&id<=1017)check(eq(encode(id),c),'encoder');
    else check(decode(c)===null,'reserved');
    return c;
  });
  const histogram={};
  for(let x=0;x<32;x++) {
    check(T(x)===shift(x),'T');
    for(let y=0;y<32;y++)check(T(x^y)===(T(x)^T(y)),'linearity');
  }
  for(let u=0;u<5;u++)for(let v=0;v<u;v++){
    const pairs=new Set(words.map(c=>c[u]+32*c[v]));
    check(pairs.size===1024,'pair-rank');
  }
  for(let a=1;a<=1017;a++)for(let b=1;b<a;b++){
    const d=words[a].reduce((n,w,i)=>n+(w!==words[b][i]),0);
    histogram[d]=(histogram[d]||0)+1;
  }
  check(Object.keys(histogram).length===2&&histogram[4]+histogram[5]===1017*1016/2,'distance');
  return {pairs:1017*1016/2,histogram,informationPairsChecked:10};
}
function substitutions(wire){
  const build=wire?encodeWire:encode,read=wire?decodeWire:decode,n=wire?6:5;
  let clean=0,single=0,double=0,swapped=0;
  for(let address=1;address<=1017;address++){
    const c=build(address),y=c.slice(),good=read(y);
    check(good?.address===address&&!good.changed,'clean');clean++;
    for(let i=0;i<n;i++){
      for(let e=1;e<32;e++){
        y[i]=c[i]^e;
        const a=read(y);
        check(a?.address===address&&a.changed,'single');single++;
        for(let j=0;j<i;j++) {
          for(let f=1;f<32;f++){
            y[j]=c[j]^f;
            check(read(y)===null,'double');double++;
          }
          y[j]=c[j];
        }
      }
      y[i]=c[i];
      if(i>0&&c[i]!==c[i-1]){
        y[i]=c[i-1];y[i-1]=c[i];
        check(read(y)===null,'swap');swapped++;
        y[i]=c[i];y[i-1]=c[i-1];
      }
    }
  }
  check(single===n*31*1017&&double===n*(n-1)*31*31*1017/2,'coverage');
  return {n,clean,single,double,swapped};
}
function universe(){
  // Traverse the entire 32^5 domain. Clean and distance-one cases are
  // independently covered by substitutions(). Count to exclude other accepts.
  const c=[0,0,0,0,0],states=new Set();
  let clean=0,changed=0,bad=0;
  for(let u=0;u<2**25;u++){
    c[0]=u&31;c[1]=(u>>>5)&31;c[2]=(u>>>10)&31;c[3]=(u>>>15)&31;c[4]=(u>>>20)&31;
    const r=decode(c);
    if(r===null){bad++;continue;}
    if(r.changed)changed++;else clean++;
    states.add(r.address+(r.changed?1024:0));
  }
  check(clean===1017&&changed===1017*155&&bad===2**25-clean-changed,'strict radius');
  states.add(-1);
  for(const s of states)for(let w=0;w<32;w++){
    const want=s<0?-1:w===31?s:s>=1024?-1:s+1024;
    check(take(s,5,w)===want,'flush extension');
  }
  check(states.size===2035,'reachable');
  const wireAccepted=32*clean+changed;
  return {n5:{total:2**25,clean,changed,rejected:bad},
    flushStateTransitions:states.size*32,n6Derived:{total:2**30,accepted:wireAccepted,rejected:2**30-wireAccepted}};
}
function states(){
  const counts={},sets=new Set(),full=new Set();
  for(let prefix=0;prefix<32768;prefix++){
    const a=prefix&31,b=(prefix>>5)&31,z=prefix>>10,p=a^b^z;
    if(!p)continue;
    const ids=[a+32*b,(a^p)+32*b,a+32*(b^p)].filter(x=>x>=1&&x<=1017).sort((x,y)=>x-y);
    counts[ids.length]=(counts[ids.length]||0)+1;
    sets.add(ids.join(','));
    if(ids.length===3)full.add(ids.join(','));
  }
  check(full.size===counts[3]&&full.size>16384&&!sets.has(''),'three-word lower bound');
  return {thirdWordNonzeroSyndrome:counts,distinctSets:sets.size,thirdWordResiduals:sets.size+1017+1,
          fourthWordResiduals:2*1017+1,peakBitsTypedInput:15};
}
function boundaries(){
  let malformed=0,wrongLength=0,invalidAddress=0;
  for(const a of [0,-1,1018,1023,1024,1.5,NaN,Infinity,null,false,'1']){
    let caught=false;
    try{encode(a);}catch(_){caught=true;}
    check(caught,'invalid address');invalidAddress++;
  }
  for(const [build,read] of [[encode,decode],[encodeWire,decodeWire]]){
    for(let a=1;a<=1017;a++){
      const c=build(a);
      for(let i=0;i<=c.length;i++){
        for(let w=0;w<32;w++){
          const r=c.slice();r.splice(i,0,w);
          check(read(r)===null,'insert');wrongLength++;
        }
        if(i===c.length)continue;
        const r=c.slice();r.splice(i,1);
        check(read(r)===null,'delete');wrongLength++;
        for(const z of [-1,32,null,undefined,false,'2',NaN,Infinity,1.5,{},[]]){
          const q=c.slice();q[i]=z;check(read(q)===null,'word domain');malformed++;
        }
      }
    }
    for(const v of [null,{},true,undefined,[],24,'12345']){check(read(v)===null,'packet type');malformed++;}
  }
  const triple=[2,0,2,2,1],alias=encode(35).slice();alias.splice(1,1);alias.push(11);
  check(decode(triple)?.address===2&&eq(alias,encode(67)),'known limits');
  const tail=encodeWire(1);tail[0]^=1;tail[5]^=1;
  check(decodeWire(tail)===null&&decode(tail.slice(0,5))?.address===1,'unobserved flush');
  return {invalidAddress,malformed,wrongLength,
    threeSubstitutions:{from:1,received:triple,to:decode(triple)},
    insertAndDelete:{from:35,received:alias,to:decode(alias)},
    hiddenFlushPlusCoreError:{observed:tail,core:decode(tail.slice(0,5)),wire:decodeWire(tail)}};
}
const results={distance:distances(),core:substitutions(false),wire:substitutions(true),
  universe:universe(),streaming:states(),limits:boundaries(),
  vectors:[1,31,32,35,67,511,1000,1017].map(address=>({address,wire:encodeWire(address)}))};
console.log(JSON.stringify(results,null,2));
