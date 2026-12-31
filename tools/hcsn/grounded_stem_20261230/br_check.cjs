'use strict';
const {build,deploy,packed}=require('./br_scene.cjs');
const {target,lex}=require('./br_fit.json');
const {pack}=require('./br_edit.cjs');
const {compact,battery}=require('./bp_logic.cjs');
const {check}=require('./sv_form.cjs');
const {digest}=require('./gsm_edit.cjs');
function verify(){
  const ref=battery(compact(packed));
  const base=['red','blue','green'],names=['cube','ring'];
  let scenes=0,queries=0,split=0;
  const option=n=>'('+String.fromCharCode(65+n)+')';
  const counts=Array.from({length:10},(_,k)=>option(k)+' '+k).join(' ');
  const shades=base.map((s,j)=>option(j)+' '+s).join(' ');
  for(let a=0;a<6;a++)for(let b=0;b<6;b++)for(let c=0;c<6;c++){
    const v=[a,b,c],w=[1,2,3],body='Here are: '+v.map((k,i)=>w[i]+' '+base[k>>1]+' '+names[k&1]+(i?'s':'')).join(', ')+'. ';
    scenes++;
    function test(q,opts,k,r){
      const x=build(body+q+' Options: '+opts,null);
      check(x?.r===r,'role');
      const old=deploy(x,packed),z=deploy(x,target);
      check(old===null&&z===option(k),'reference');
      queries++;
      const diff=deploy(x,lex)!==z;
      if(diff)check(!r&&k===1,'tie effect');
      split+=diff;
    }
    for(let j=0;j<3;j++){
      for(let h=0;h<2;h++){
        test('Is there a '+base[j]+' '+names[h]+'?','(A) yes (B) no',v.includes(2*j+h)?0:1,0);
        const t=v.reduce((s,k,i)=>s+((k>>1)!==j&&(k&1)===h?w[i]:0),0);
        test('Remove all '+base[j]+' objects. How many '+names[h]+'s remain?',counts,t,1);
      }
      if(v.filter(k=>(k>>1)===j).length===1){
        const anchor=v.findIndex(k=>(k>>1)===j);
        for(const d of [1,-1])for(let u=0;u<3;u++){
          const n=v.reduce((s,k,i)=>s+(d*(i-anchor)>0&&(k>>1)!==u?w[i]:0),0);
          test('How many non '+base[u]+' objects are to the '+(d>0?'right':'left')+' of the '+base[j]+' object?',counts,n,2);
        }
      }
    }
    for(const d of [0,2])test('What color is the '+(d?'right':'left')+' most object?',shades,v[d]>>1,3);
  }
  let vectors=0,changed=0,legacy=0;
  for(let r=0;r<4;r++)for(let k=0;k<13;k++){
    const c=target[7].slice(12);c[r]=k;
    const w=pack(c);
    check(digest(battery(compact(w)))===digest(ref),'legacy');
    legacy+=ref.length;
    for(let s=0;s<4;s++)for(let j=0;j<4;j++){
      const call=(b)=>{const id=b[7][b[s][b[3][0]]];return id?compact(b).member(id-1,j>>1,j%2):null};
      const delta=call(w)!==call(target);
      check(!delta||r===s,'locality');
      vectors++;changed+=delta;
    }
  }
  check(split>0,'identification');
  return {scenes,queries,split,vectors,changed,legacy};
}
module.exports={verify};
if(require.main===module)process.stdout.write(JSON.stringify(verify())+'\n');
