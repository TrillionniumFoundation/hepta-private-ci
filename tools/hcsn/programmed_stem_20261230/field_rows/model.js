'use strict';
// Three nodes, one directed relation with its transpose. Two independent immutable row flags.
function assert(ok){if(!ok)throw new Error('finite model mismatch')}
function oracle(mask,a,plan){
  let active=1<<a;
  for(const rev of plan){
    let step=0;
    for(let u=0;u<3;u++)if(active>>u&1)
      for(let v=0;v<3;v++)if(mask>>((rev?v:u)*3+(rev?u:v))&1)step|=1<<v;
    active=step&~(1<<a);
  }
  return active;
}
function project(mask){
  let f=[0,0,0,0,0,0,1,1];
  for(let u=0;u<3;u++)for(let v=0;v<3;v++)if(mask>>(3*u+v)&1){
    f[u]|=1<<v;f[v+3]|=1<<u;
  }
  return Object.freeze(f)
}
function read(x,a,plan){
  let active=1<<a;
  for(const rev of plan){
    let step=0;
    for(let u=0;u<3;u++)if(active>>u&1)step|=x[u+3*rev];
    active=step&~(1<<a);
  }
  return active;
}
function patch(x,u,v,t){
  const update=(old,k)=>t?old|(1<<k):old&~(1<<k);
  if(!!(x[u]>>v&1)===t)return [];
  return [[u,update(x[u],v)],[3+v,update(x[3+v],u)]];
}
function verify(x,u,v,t,rows){
  const old=!!(x[u]>>v&1);
  if(t===old)return rows.length===0;
  return rows.length===2&&rows[0][0]===u&&rows[1][0]===v+3&&
    rows[0][1]===(x[u]^(1<<v))&&rows[1][1]===(x[3+v]^(1<<u));
}
function execute(){
  const z={parents:512,transitions:0,certificates:0,invalid:0,ordered_reads:0,unchanged:0,forged_whole_graphs:0};
  for(let mask=0;mask<512;mask++){
    const x=project(mask);
    for(let u=0;u<3;u++)for(let v=0;v<3;v++){
      const next=mask^(1<<(3*u+v)),t=!!(next>>(3*u+v)&1),rows=patch(x,u,v,t);
      assert(verify(x,u,v,t,rows));z.certificates++;
      const y=x.slice();for(const [k,val] of rows)y[k]=val;Object.freeze(y);
      assert(JSON.stringify(y)===JSON.stringify(project(next)));
      assert(!patch(y,u,v,t).length&&verify(y,u,v,t,[]));
      assert(verify(y,u,v,!t,patch(y,u,v,!t)));
      for(const bad of [[],rows.slice(0,1),rows.slice(1),rows.concat([[6,2]]),rows.concat(rows),[[u,x[u]],rows[1]]]){
        assert(!verify(x,u,v,t,bad));z.invalid++;
      }
      // Another structurally valid full image, equivalent only on the declared rows.
      const altered=y.slice();altered[6]=2;
      assert(rows.every(([k,val])=>altered[k]===val)&&altered[6]!==x[6]);z.forged_whole_graphs++;
      for(let a=0;a<3;a++)for(let n=1;n<=3;n++)for(let k=0;k<(1<<n);k++){
        const p=Array.from({length:n},(_,j)=>k>>j&1),b=read(x,a,p),c=read(y,a,p);
        assert(b===oracle(mask,a,p)&&c===oracle(next,a,p));
        z.ordered_reads+=2;z.unchanged+=Number(b===c);
      }
      z.transitions++;
    }
  }
  return z;
}
if(typeof module!=='undefined'&&typeof require!=='undefined'&&require.main===module)
  console.log(JSON.stringify(execute()));
