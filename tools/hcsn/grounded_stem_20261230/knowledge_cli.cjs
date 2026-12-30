'use strict';
const fixtures=function fixtures(K,E){
  const fixture='QX|AS|Arcland|Fir Bay|XQQ|xz\nQY|EU|Farnor|Point Bay|XQQ|xz\n';
  const {table}=K.compile(fixture);
  const out=E(K,K.system(fixture,table),[
    '#Q What is the capital of Arcland?\n^ Fir Bay\nA Fir Bay\nB Point Bay\n#Q Where is the capital of Arcland?\n^ Empty\n',
    '#Q What is the capital of Farnor?\n^ Point Bay\n#Q What is the continent of Mars?\n^ \n',
    JSON.stringify({QX:{name:'Arcland',capital:'Fir Bay',continent:'AS',currency:['XQQ'],languages:['xz']},
                    QY:{name:'Farnor',capital:'Point Bay',continent:'EU',currency:['XQQ'],languages:['xz']}})
  ]);
  if(out.geography.trigger.full.right!==1||out.world.malformed!==1||out.countries.cross.full.right!==6||
      out.countries.cross.single.given!==0||out.countries.cross.planned[2]!==6||out.pass)throw Error('fixture');
  return true;
};
if(typeof module!=='undefined'&&require.main===module){
  const fs=require('node:fs'),crypto=require('node:crypto'),assert=require('node:assert/strict');
  const hash=s=>crypto.createHash('sha256').update(s).digest('hex');
  const read=f=>fs.readFileSync(__dirname+'/'+f,'utf8');
  const lines=read('knowledge_frozen.sha256').trim().split('\n');
  for(const line of lines){const [sha,f]=line.split('  ');assert.equal(hash(read(f)),sha,f)}
  const K=require('./knowledge_bank.cjs'),E=require('./knowledge_score.cjs');
  const F=read('knowledge_facts.txt'),mode=process.argv[2]||'dev';
  if(mode==='dev'){
    const result=require('./knowledge_dev.cjs')(K,F,hash);
    assert.deepEqual(result,require('./knowledge_dev.json'));assert.ok(fixtures(K,E));
    console.log(JSON.stringify(result));
  }else if(mode==='export'){
    const dest=process.argv[3];assert.ok(dest);
    fs.writeFileSync(dest,K.compile(F).table,{flag:'wx'});
  }else if(mode==='score'){
    const receipt=process.argv[6];
    const physical=receipt?new Int8Array(fs.readFileSync(receipt)):null;
    const model=K.system(F,physical);
    const inputs=require('./knowledge_sources.json').map((src,i)=>{
      const bytes=fs.readFileSync(process.argv[3+i]);
      const id=crypto.createHash('sha1').update('blob '+bytes.length+'\0').update(bytes).digest('hex');
      assert.equal(src.bytes,bytes.length,'source length');
      assert.equal(src.git_blob,id,'source identity');
      return bytes.toString('utf8');
    });
    const output=E(K,model,inputs);
    console.log(JSON.stringify({readout:receipt?'provided_int8':'ideal_projection_binary64',output}));
  }else throw Error('dev | export NEW_FILE | score GEOGRAPHY WORLD COUNTRIES [INT8_READOUT]');
}
