const fs = require('node:fs'), path = require('node:path'), crypto = require('node:crypto');
const {prepare, receiver} = require('../bit_channel/study.cjs');
const [folder, original, output] = process.argv.slice(2);
const base = JSON.parse(fs.readFileSync(original));
const provenance = {
 PickupGestureWiimoteZ:{url:'https://github.com/aeon-toolkit/aeon/tree/main/aeon/datasets/data/PickupGestureWiimoteZ',TRAIN:'5c27e521247bb10dfc47e0bcb6fa4dea8908ac76',TEST:'68af47f4fffdc32732b3589a1f5cc4410c7c5525'},
 RacketSports:{url:'https://www.timeseriesclassification.com/aeon-toolkit/RacketSports.zip',archive_sha256:'230c10f30f6800297313eb9aa77a9c2c8ba0714ce1364d3356cb3c342f69a90a',TRAIN:'7cc42fd83fa8d93edebf5130adeae7de6cbd9570',TEST:'e48fa36aea71cc1ea3164014c2d7b02c56701856'}
};
for(const [name,parts] of Object.entries(provenance)) {
  function read(part){
    const raw=fs.readFileSync(path.join(folder,`${name}_${part}.ts`));
    if(crypto.createHash('sha1').update(`blob ${raw.length}\0`).update(raw).digest('hex')!==parts[part])throw Error('source mismatch');
    return raw.toString('utf8');
  }
  const {train,test,labels}=prepare(read('TRAIN'),read('TEST'));
  const pack=rows=>({x:rows.map(s=>s.x),y:rows.map(s=>s.y)});
  base.corpora[name]={train:pack(train),test:pack(test),classes:labels};
}
base.features.noFeedback=receiver('noFeedback').map(v=>v.slice(1));
base.features.walsh=Array.from({length:64},(_,z)=>{
  const a=Array.from({length:6},(_,j)=>2*((z>>j)&1)-1),r=[...a];
  for(let j=0;j<6;j++)for(let k=j+1;k<6;k++)r.push(a[j]*a[k]);
  for(const k of [2,3,4])r.push(a[0]*a[1]*a[k]);
  return r;
});
base.provenance=provenance;fs.writeFileSync(output,JSON.stringify(base));
