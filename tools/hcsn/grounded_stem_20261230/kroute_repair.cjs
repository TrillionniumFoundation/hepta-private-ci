'use strict';
// SEC/DED experiment over row symbols, not over bytes or arbitrary database changes.
const ensure=(ok,word)=>{if(!ok)throw Error(word)};
const rem=x=>((x%11)+11)%11;
const pair=(x,y)=>x===y;
const same=(a,b)=>a.length===b.length && a.every((x,j)=>pair(x,b[j]));
const seq=n=>Array.from({length:n},(_,j)=>j);
const triple=x=>[x%11,Math.floor(x/11)%11,Math.floor(x/121)];
const word=(r,j)=>r[j]+11*r[j+1]+121*r[j+2];
const scalar=n=>Number.isInteger(n)&&n>=0&&n<11;
const address=n=>Number.isInteger(n)&&n>=1&&n<=1017;
const relation=v=>v===0||v===1023||address(v);
const H=seq(24).map(j=>{
  const x=(j+1)%11,y=Math.floor((j+1)/11);
  return [1,x,y,(x*x+y*y)%11,0];
}).concat([[-1,0,0,0,0],[0,-1,0,0,1],[0,0,-1,0,1],[0,0,0,-1,0],[0,0,0,0,-1]]);
const width=m=>m===-1?3:5;
function map(m){
  ensure([-1,0,1,2].includes(m),'layout');
  if(m===-1)return seq(27);
  const r=seq(27);
  for(let j=0;j<2;j++)if(j<m)r[j]=27+j;else r.push(27+j);
  return r;
}
function key(r,n){
  let code=0;
  for(let k=0;k<n;k++){
    let z=0;
    for(let j=0;j<r.length;j++)z+=H[j][k]*r[j];
    code=code*11+rem(z);
  }
  return code;
}
function valid(r,id,n){
  if(!address(id)||word(r,0)!==id||key(r,n)!==0)return false;
  for(let j=3;j<24;j+=3)if(!relation(word(r,j)))return false;
  return true;
}
function oldRow(id,values){
  ensure(address(id)&&values.length===7&&values.every(relation),'input');
  const r=[id,...values].flatMap(triple);
  return r.concat(seq(3).map(k=>rem(r.reduce((s,v,i)=>s+H[i][k]*v,0))));
}
function lift(old){
  ensure(old.length===27&&old.every(scalar)&&valid(old,word(old,0),3),'legacy row');
  return old.concat(rem(old.reduce((s,v,j)=>s+H[j][3]*v,0)),rem(old[25]+old[26]));
}
function send(old,m=0){
  const full=lift(old);
  return map(m).map(i=>full[i]);
}
function reader(m=0){
  const n=width(m),order=map(m),table=new Int16Array(11**n),faults=[];
  for(const i of order)for(let a=1;a<=10;a++){
    const delta=H[i].slice(0,n).map(x=>rem(x*a));
    const s=delta.reduce((t,x)=>11*t+x,0);
    ensure(s!==0&&!table[s],'duplicate column');
    faults.push({i,a,delta});
    table[s]=faults.length;
  }
  function receive(wire,id){
    if(!address(id)||!Array.isArray(wire)||wire.length!==order.length)return null;
    const r=m===-1?new Array(27):new Array(29);
    for(let j=0;j<order.length;j++){
      if(!scalar(wire[j]))return null;
      r[order[j]]=wire[j];
    }
    if(m>0){
      r[0]=id%11;
      if(m===2)r[1]=Math.floor(id/11)%11;
    }
    const s=key(r,n),k=table[s];
    if(s!==0){
      if(!k)return null;
      const {i,a}=faults[k-1];
      r[i]=rem(r[i]-a);
    }
    if(!valid(r,id,n))return null;
    return {row:r.slice(0,27),fixed:k?Math.floor((k-1)/10)+1:0};
  }
  return {receive,order,table,faults};
}
function diff(a,b){
  return seq(a.length).filter(j=>a[j]!==b[j]).map(j=>j+1);
}

// Any appended alphabet must also work on this legal family with a fixed address.
function lower(){
  const base=oldRow(1,[0,0,0,484,847,363,0]);
  const vertices=[11,13,14,15,16,17,18,19,20,21,26], bad=[],edges=[];
  for(const u of vertices)for(const v of vertices)if(u<v){
    let point=null;
    for(let a=1;a<=10;a++)for(let b=1;b<=10;b++){
      const r=base.slice();
      r[11]=rem(r[11]+3);
      r[u-1]=rem(r[u-1]+a);
      r[v-1]=rem(r[v-1]+b);
      if(!key(r,3)){ensure(!point,'duplicate solution');point=r}
    }
    ensure(point && diff(base,point).length===3,'central distance');
    if(valid(point,1,3))edges.push({u,v,point});else bad.push([u,v]);
  }
  let adjacent=0;
  for(let i=0;i<edges.length;i++)for(let j=0;j<i;j++){
    const a=edges[i],b=edges[j],share=[a.u,a.v].some(x=>x===b.u||x===b.v);
    ensure(diff(a.point,b.point).length===(share?3:4),'edge distance');
    if(share)adjacent++;
  }
  const matching=Math.floor(vertices.length/2);
  const symbols=1+Math.ceil(edges.length/matching);
  ensure(edges.length===51&&symbols===12,'lower bound');
  return {vertices,bad,legal:edges.length,adjacent,matching,alphabet_at_least:symbols};
}

function enumerate(m){
  const {receive,order,table,faults}=reader(m),n=width(m),t=order.length;
  const original=oldRow(1,[0,0,0,0,0,0,0]),wire=send(original,m);
  ensure(receive(wire,1).fixed===0 && !receive(wire,0) && !receive(wire,1018),'address');
  for(const v of [true,-1,11,1.5,null])ensure(!receive([v,...wire.slice(1)],1),'invalid symbol');
  ensure(!receive(wire.slice(1),1)&&!receive([...wire,0],1),'framing');
  let one=0,two=0,three=0,doubleCollisions=0,doubleAccepted=0,tripleCollisions=0,tripleAccepted=0;
  for(let i=0;i<t;i++)for(let a=1;a<=10;a++){
    const p=wire.slice();
    p[i]=(p[i]+a)%11;
    const ok=receive(p,1);
    ensure(ok&&same(ok.row,original)&&ok.fixed===i+1,'single');
    one++;
    const A=faults[10*i+a-1].delta;
    for(let j=i+1;j<t;j++)for(let b=1;b<=10;b++){
      const B=faults[10*j+b-1].delta,C=A.map((x,k)=>(x+B[k])%11);
      const s=C.reduce((x,y)=>11*x+y,0);
      ensure(s!==0,'two undetected');
      const q=p.slice();
      q[j]=(q[j]+b)%11;
      const answer=receive(q,1);
      if(table[s])doubleCollisions++;
      if(answer)doubleAccepted++;
      if(m!==-1)ensure(!table[s]&&!answer,'two mistaken');
      two++;
      if(m===-1)continue;
      for(let k=j+1;k<t;k++)for(let c=1;c<=10;c++){
        const D=faults[10*k+c-1].delta;
        let value=0;
        for(let z=0;z<n;z++)value=value*11+(C[z]+D[z])%11;
        ensure(value!==0,'three undetected');
        three++;
        if(table[value]){
          tripleCollisions++;
          const w=q.slice();
          w[k]=(w[k]+c)%11;
          const got=receive(w,1);
          if(got){
            ensure(!same(got.row,original),'three silently fixed');
            tripleAccepted++;
          }
        }
      }
    }
  }
  ensure(one===10*t&&two===50*t*(t-1)&&three===(m===-1?0:1000*t*(t-1)*(t-2)/6),'denominator');
  let wrong=0;
  // For an unchanged foreign wire the residual depends only on the replaced address digits.
  // Check the full decoder over all ordered pairs, using different payloads at the source.
  for(let i=1;i<=1017;i++){
    const x=send(oldRow(i,[i,0,1023,42,0,0,0]),m);
    for(let j=1;j<=1017;j++)if(i!==j){
      ensure(!receive(x,j),'foreign row');
      wrong++;
    }
  }
  return {omitted:m,length:t,one,two,doubleCollisions,doubleAccepted,three,
          tripleCollisions,tripleAccepted,wrong};
}

function witnesses(){
  const base=oldRow(1,[0,0,0,0,0,0,0]),target=oldRow(1,[221,0,0,0,0,0,0]);
  const legacy=base.slice();legacy[3]=1;legacy[4]=9;
  ensure(same(reader(-1).receive(legacy,1).row,target),'old misrepair');
  for(const m of [0,1,2]){
    const v=send(base,m);v[3]=1;v[4]=9;
    ensure(!reader(m).receive(v,1),'double');
    v[5]=1;
    ensure(same(reader(m).receive(v,1).row,target),'triple witness');
  }
  const foreign=oldRow(453,[10,0,0,0,0,0,0]);
  for(const m of [0,1,2]){
    const x=send(foreign,m),y=send(base,m),where=diff(x,y);
    ensure(same(where,[1,2,3,4].slice(m))&&!reader(m).receive(x,1),'wrong witness');
    for(const j of where.slice(0,-2))x[j-1]=y[j-1];
    ensure(!reader(m).receive(x,1),'wrong within bound');
    x[2]=y[2];
    ensure(same(reader(m).receive(x,1).row,base),'wrong outside bound');
  }
  return {legacy_distance:diff(base,target),extended_distance:diff(lift(base),lift(target)),
          old_two_to:221,new_three_to:221,foreign:[453,1],foreign_distance:[4,3,2]};
}

function run(){
  return {schema:'kroute.repair.v1',lower:lower(),witnesses:witnesses(),
          counts:[-1,0,1,2].map(enumerate)};
}

// A symbol error in the base-11 channel is not the same fault as a byte flip.
function pack(wire,m=0){
  ensure([0,1,2].includes(m)&&wire.length===29-m,'frame length');
  let t=0n;
  for(let i=wire.length-1;i>=0;i--){
    ensure(scalar(wire[i]),'symbol range');
    if(i<27)t=t*11n+BigInt(wire[i]);
  }
  const b=new Uint8Array(m===2?12:13);
  for(let i=0;i<12;i++){b[i]=Number(t&255n);t>>=8n}
  if(m!==2)b[12]=wire[27]+(m===0?11*wire[28]:0);
  return b;
}
function unpack(b,m=0){
  ensure([0,1,2].includes(m)&&b instanceof Uint8Array&&b.length===(m===2?12:13),'framing');
  let n=0n;
  for(let j=11;j>=0;j--)n=n*256n+BigInt(b[j]);
  ensure(n<11n**27n,'noncanonical word');
  const r=n.toString(11).padStart(27,'0').split('').reverse().map(x=>parseInt(x,11));
  if(m!==2){
    ensure(b[12]<(m===0?121:11),'noncanonical trailer');
    r.push(b[12]%11);
    if(m===0)r.push(Math.floor(b[12]/11));
  }
  return r;
}
function codec(m=0){
  ensure([0,1,2].includes(m),'layout');
  const {receive}=reader(m);
  return {encode:row=>pack(send(row,m),m),decode:(bytes,id)=>receive(unpack(bytes,m),id)};
}
module.exports={oldRow,codec,pack,unpack,run};
if(require.main===module)console.log(JSON.stringify(run(),null,2));
