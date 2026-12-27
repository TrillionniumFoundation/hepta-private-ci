import {readFileSync} from 'node:fs';
import {deepStrictEqual} from 'node:assert';
function verifyClock(v){
  const med=seq=>{
    let a=seq.slice().sort((a,b)=>a-b);
    if(a.length!==24)throw Error('pairs');
    return (a[11]+a[12])/2;
  };
  if(v.rows.length!==576)throw Error('rows');
  const out={};
  for(const mode of ['cold','cached']){
    let tmp={},pos={};
    for(const [k,i,n,prep,fit,read,wall,cpu] of v.rows) {
      if(k!==mode)continue;
      const sample=tmp[i]??={};
      if(sample[n]||Math.min(prep,fit,read,wall,cpu)<=0||wall!==prep+fit+read)throw Error('timing');
      (pos[n]??=Array(12).fill(0))[Object.keys(sample).length]++;
      sample[n]=[prep,fit,read,wall,cpu];
    }
    if(Object.values(pos).some(p=>p.some(x=>x!==2)))throw Error('order');
    let s=v.summary[mode],by=Object.values(tmp);
    for(let [k,a] of Object.entries(s.medians)) {
      if(a.some((x,i)=>med(by.map(t=>t[k][i]))!==x))throw Error('medians');
    }
    let result=out[mode]={}
    for(const [k,a] of Object.entries(s.other_over_H)){
      for(let j=0;j<2;j++){
        let q=by.map(t=>t[k][4-j]/t.H[4-j]);
        if(q.filter(x=>x>1).length!==a[j][1]||med(q)!==a[j][0])throw Error('ratio');
      }
      result[k]=[0,1].map(r=>by.filter((t,i)=>i%2===r&&t.H[3]<t[k][3]).length);
    }
  }
  if(med(v.solve.map(([a,b])=>b/a))!==v.solve_ratio)throw Error('solve');
  return out;
}
const v=JSON.parse(readFileSync(new URL('./mass_preserve_clock.json',import.meta.url),'utf8'));
deepStrictEqual(verifyClock(v),{"cold":{"B":[0,0],"Bfix":[12,9],"reverse":[11,9],"spectral":[12,12],"train":[12,12]},"cached":{"B":[0,0],"Bfix":[11,11],"reverse":[8,9],"spectral":[7,4],"train":[12,12]}});
