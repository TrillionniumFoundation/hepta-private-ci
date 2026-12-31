'use strict';
// A finite interface check on a synthetic fixture. No Python execution or Android replay.
const fs = require('node:fs'), crypto = require('node:crypto');
const read = n => fs.readFileSync(__dirname+'/'+n, 'utf8');
function check(x) { if(!x) throw Error('regional contract'); }
const py=read('regional_mobile.py'), verify=read('regional_mobile_verify.py');
const java=read('mobile_next_ui.java'), launcher=read('mobile_next_runtime.py');
for (const file of ['mobile_next_ui.java','mobile_next_runtime.py','mobile_next_jars.json']) {
  const sum=crypto.createHash('sha256').update(read(file)).digest('hex');
  check(py.includes("'"+file+"': '"+sum+"'"));
}
for(const key of ['final int N=6','stock%','tap [67]','open [0-9]{2}',
                  'enter [0-5] [1-9][0-9]{0,2}','ready 34','written 1','changed==1']) {
  check(key==='stock%' ? py.includes('stock%02d.tsv') : java.includes(key));
}
check(launcher.includes('def launch(folder,role,repo,cp)') && launcher.includes('def offline()'));
const names='AF AS EU NA OC SA'.split(' '), positions=[4,2,0,5,3,1];
check(py.includes('SLOTS = ('+positions.join(', ')+')'));
function valid(x) {
  return Array.isArray(x) && x.length===6 && x.every(a=>Array.isArray(a)&&a.length===3&&
    names.includes(a[0]) && a.slice(1).every(Number.isInteger) && 0<a[1]&&a[1]<a[2]&&a[2]<1000&&
    (a[2]-a[1])%10===0) && new Set(x.map(a=>a[0])).size===6 &&
    x.reduce((s,a)=>s+a[2]-a[1],0)===260;
}
function* permute(x) {
  if(!x.length) yield [];
  for(let i=0;i<x.length;i++)
    for(const tail of permute(x.filter((_,k)=>k!==i))) yield [x[i],...tail];
}
const data=names.map((k,i)=>[k,100,[150,150,200,110,120,130][i]]);
const bad = [null,data.slice(1),data.concat([data[0]]),
  ...[['AF',true,150],['SA',100,150],['ZZ',100,150],['AF',100,149],
      ['AF',100,140],['AF',0,50],['AF',950,1000],['AF',100,100],['AF',100,150,1]]
    .map(a=>[a,...data.slice(1)])];
check(bad.every(x=>!valid(x)));
let orders=0, cases=0, wrong=0;
for (const input of permute(data)) {
  check(valid(input)); orders++;
  for(let i=0;i<6;i++){
    const layout=names.slice(i+1).concat(names.slice(0,i));
    layout.splice(positions[i],0,names[i]);
    check(verify.includes("'"+layout.join(' ')+"'"));
    const initial=layout.map(label=>input.find(a=>a[0]===label)[1]);
    const goal=input.find(a=>a[0]===names[i])[2];
    const target=layout.indexOf(names[i]);
    check(target===positions[i] && /^enter [0-5] [1-9][0-9]{0,2}$/.test('enter '+target+' '+goal));
    const updated=initial.map((n,k)=>k===target?goal:n);
    const sum=v=>v.reduce((a,b)=>a+b,0);
    for(let j=0;j<6;j++) if(j!==target) {
      const other=initial.map((n,k)=>k===j?goal:n);
      check(sum(other)===sum(updated) && other[target]!==updated[target]); wrong++;
    }
    cases++;
  }
}
check(orders===720 && cases===4320 && wrong===21600);
console.log(JSON.stringify({kind:'static and synthetic only',orders,cases,wrong,invalid:bad.length}));
