'use strict';
// Independent three-bit model of the crash cuts. No Python execution.
const fs=require('node:fs'),crypto=require('node:crypto');
const read=name=>fs.readFileSync(__dirname+'/'+name,'utf8');
const digest=name=>crypto.createHash('sha256').update(read(name)).digest('hex');
function predicted(){
  let a=0,b=0,w=0,frame={};
  for(const stage of ['offline','link.pre','w.pre','W','w.post','link.post','d.pre','D','d.post','f.pre','F','f.post','link.final']){
    if(stage==='W')w++;
    else if(stage==='D')a=w;
    else if(stage==='F')b=w;
    else frame[stage]=''+a+b+w;
  }
  const restores={};
  for(let mask=1;mask<8;mask++){
    const roles=['data','fence','witness'].filter((_,i)=>mask&(1<<i));
    const [d,f,r]=[1,2,4].map(bit=>mask&bit?0:1);
    restores[roles.join('+')]=Math.max(d,f)>r?'hold':r?'repaired':'reaccepted';
  }
  const records=JSON.parse(read('kroute_sources.json')).events;
  return {schema:'kroute.witness.v1',source:digest('kroute_sources.json'),
    cuts:{event:frame,revoke:frame},restores,paired_revoke_repaired:true,
    unacknowledged_loss_reaccepted:true,equal_serial_hold:true,missing_hold:true,
    trace:records.length,last:[1,...records.at(-1).after.slice(0,6)],
    runtime:digest('kroute_witness.py'),removed:true};
}
module.exports={predicted};
if(require.main===module){
  const expected=predicted();
  if(process.argv.length===2)console.log(JSON.stringify({predicted:expected}));
  else{
    if(process.argv.length!==3)throw Error('one receipt');
    require('node:assert/strict').deepEqual(JSON.parse(fs.readFileSync(process.argv[2],'utf8')),expected);
    console.log('matched');
  }
}
