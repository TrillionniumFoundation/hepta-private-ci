import {readFileSync} from 'node:fs';
function audit(s){
  const median=a=>{a.sort((x,y)=>x-y);return .5*(a[7]+a[8]);};
  let visited=0;
  for(const g of Object.values(s.tests)){
    const counts=Array.from({length:8},()=>Array(8).fill(0));
    const a=g.log.map(rows=>{
      const r=[];
      for(const [j,[k,prep,call,all,n,f]] of rows.entries()){
        if(prep+call!==all || Math.min(prep,call)<=0 || r[k] ||
           n!==([0,1,4,6].includes(k)?1990:1242)||f!==(k===3?65:0))throw Error('row');
        counts[k][j]++;r[k]=[prep,call,all];visited++;
      }
      return r;
    });
    if(counts.some(row=>row.some(n=>n!==2)))throw Error('unbalanced order');
    for(const [i,v] of g.medians.entries())
      if(v.some((value,k)=>value!==median(a.map(r=>r[i][k]))))throw Error('median');
    for(const [k,l,m,n] of g.comparisons) {
      const ratios=a.map(r=>r[k][2]/r[l][2]);
      if(m!==median(ratios)||n!==ratios.filter(x=>x>1).length)throw Error('pair');
    }
  }
  if(visited!==896)throw Error('coverage');
  return visited;
}
console.log(audit(JSON.parse(readFileSync(new URL('mass_skip_clock.json',import.meta.url),'utf8'))));
