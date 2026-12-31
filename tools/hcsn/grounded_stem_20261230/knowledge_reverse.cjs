'use strict';
// Post-result diagnostics only. No answer-derived feature or update is returned to the model.
function diagnose(K,F,sources,first){
  const verify=(yes,k)=>{if(!yes)throw Error(k)};
  const {lex,table}=K.compile(F),snapshot=table.slice(),model=K.system(F,table);
  const lexicon=new Set();
  for(const x of lex)if(x)for(const alias of x.aliases)lexicon.add(K.words(alias));
  function decoded(s){
    const escapes={amp:'&',lt:'<',gt:'>',apos:"'",quot:'"',nbsp:' '};
    return s.replace(/&(amp|lt|gt|apos|quot|nbsp);/g,(s,k)=>escapes[k])
      .replace(/&#(x[0-9a-f]+|\d+);/gi,(s,n)=>{
        const k=n.startsWith('x')?parseInt(n.slice(1),16):Number(n);
        return k>=0&&k<=1114111?String.fromCodePoint(k):s;
      });
  }
  const diagnostics={};
  for(const [index,name] of ['geography','world'].entries()){
    const x={rows:0,representable:0,inLexOnlyRefused:0,wrongRepresentable:0,
      wrongUnrepresentable:0,rawCorrectBlocked:0,rawWrongBlocked:0,keptRight:0,
      invalidRecords:0,twoHopRight:0,twoHopWrong:0};
    const records=sources[index].split(/^#Q[ \t]*/m).slice(1);
    for(const block of records){
      const lines=block.split(/\r?\n/),q=decoded(lines.shift().trim()),v=K.words(q);
      const p=model.predict(q);
      const refs=lines.filter(a=>/^\s*\^/.test(a)).map(a=>K.words(decoded(a.replace(/^\s*\^\s*/,''))));
      if(refs.length!==1||!refs[0]||!v){x.invalidRecords++;continue}
      if(!K.cue.test(v)||(' '+v+' ').includes(' '+refs[0]+' '))continue;
      x.rows++;
      const target=refs[0],possible=lexicon.has(target);
      const ok=id=>id&&lex[id].aliases.some(a=>K.words(a)===target);
      if(possible)x.representable++;
      if(p.full){
        verify(p.raw===p.full,'guard changed target');
        if(ok(p.full))x.keptRight++;
        else if(possible)x.wrongRepresentable++;
        else x.wrongUnrepresentable++;
        if(p.hops===2){if(ok(p.full))x.twoHopRight++;else x.twoHopWrong++}
      }else if(possible)x.inLexOnlyRefused++;
      if(p.raw&&!p.full){if(ok(p.raw))x.rawCorrectBlocked++;else x.rawWrongBlocked++}
    }
    const a=first.output[name].absent;
    verify(x.rows===a.n&&x.keptRight===a.full.right&&x.keptRight+x.rawCorrectBlocked===a.raw.right,'frozen scores');
    verify(x.representable===x.inLexOnlyRefused+x.wrongRepresentable+x.keptRight,'lexical partition');
    verify(x.keptRight+x.wrongRepresentable+x.wrongUnrepresentable===a.full.given,'attempts');
    diagnostics[name]=x;
  }
  let offered=0,rejected=0,rawRecoverable=0;
  for(const row of Object.values(JSON.parse(sources[2]))){
    if(!row.capital.trim())continue;
    offered++;
    const q='Name the country for which '+row.capital+' is the capital.',p=model.predict(q);
    if(!p.full)rejected++;
    if(p.raw&&!p.full)rawRecoverable++;
  }
  const c=first.output.countries.all.country;
  verify(offered===c.n&&rejected===offered&&rawRecoverable===c.raw.given,'inverse');
  verify(snapshot.every((v,i)=>table[i]===v),'immutable');
  diagnostics.inverse={offered,rejected,rawRecoverable};
  return diagnostics;
}

// Additional integer readout for a positive relative clause. Only an existing
// frozen inverse answer can be released. No factual write or change to the old guard.
const weight=Object.freeze([1,1,1,1,1,1,1]);
const accept=bits=>bits.length===7&&bits.every(x=>x===0||x===1)&&
  weight.reduce((s,w,i)=>s+w*bits[i],0)>=7;
function repair(K,model){
  const {lex}=model,soft=K.reader(lex,false),guard=K.reader(lex,true);
  const clean=s=>K.words(s.replace(/['’]s\b/gi,''));
  const prefix=/^(?:(?:please )?(?:name|identify|specify|give|tell me|indicate)(?: the name of)? |(?:what|which) is (?:the name of )?)(?:the )?(?:country|nation)$/;
  const suffix=/^(.+) (?:is|serves as|acts as|functions as) (?:the |its )?(?:(?:national|official|federal) )?(?:capital|capital city|seat of government)$/;
  return function(q){
    const prev=model.predict(q);
    if(prev.full||prev.hops||!prev.raw)return {...prev,prior:prev.full,changed:false};
    const raw=soft(q),t=clean(q),pieces=t.split(/ (?:for|in|of) which /);
    if(!raw||pieces.length!==2)return {...prev,prior:prev.full,changed:false};
    const [i,route]=raw,after=suffix.exec(pieces[1]);
    const sanitized=guard(t.replace(/ (for|in|of) which /,' $1 that '));
    const bits=[
      +(!prev.full&&!prev.hops&&prev.raw!==0),
      +(route.length===1&&route[0]===1&&lex[i]?.type==='city'),
      +(lex[prev.raw]?.type==='country'),
      +prefix.test(pieces[0]),+(after!==null),
      +(after!==null&&lex[i].aliases.some(s=>clean(s)===after[1])),
      +(!!sanitized&&sanitized[0]===i&&sanitized[1].length===1&&sanitized[1][0]===1)
    ];
    if(!accept(bits))return {...prev,prior:prev.full,changed:false};
    return {...prev,prior:0,full:prev.raw,single:prev.raw,hops:1,changed:true};
  };
}
function checks(K,model){
  const patched=repair(K,model);
  const x={bitPatterns:0,admitted:0,targets:0,changed:0,invalid:0,rawInvalid:0,originalInvalid:0,
    newInvalid:0,protected:0,protectedChanges:0};
  for(let i=0;i<128;i++){
    const pass=accept(weight.map((_,b)=>(i>>b)&1));x.bitPatterns++;x.admitted+=Number(pass);
    if(pass!==(i===127))throw Error('gate');
  }
  for(const c of model.lex)if(c?.type==='city'){
    const s=c.aliases[0];
    const pos='Name the country for which '+s+' is the capital.';
    const p=patched(pos);x.targets++;x.changed+=Number(p.changed);
    const bad=[
      'Which architect designed the country for which '+s+' is the capital?',
      'Is this the country for which '+s+' is the capital?',
      'Identify the country for which '+s+' is not the capital.',
      'Name the country for which '+s+' was the capital.',
      'Name the country for which '+s+' may become the capital.',
      'Name the fictional country for which '+s+' is the capital.',
      'Name the country for which New '+s+' is the capital.',
      'Name the country for which '+s+' is near the capital.',
      'Name the country for which '+s+' is the capital of a province.',
      'Name the country for which '+s+' is the capital and state its language.',
      'Name the region for which '+s+' is the capital.',
      'What is the country for which '+s+' is the former seat of government?'
    ];
    for(const q of bad){
      const v=patched(q);x.invalid++;
      if(v.raw)x.rawInvalid++;
      if(v.prior)x.originalInvalid++;
      if(v.changed)x.newInvalid++;
    }
    for(const q of ['What country is '+s+' the capital of?',
      'On which continent is '+s+'?', 'Which language is spoken in '+s+'?',
      'Tell me a currency used in '+s+'.']){
      x.protected++;const v=patched(q);if(v.prior!==v.full)x.protectedChanges++;
    }
  }
  return x;
}
function replay(K,E,model,old,inputs){
  const probe=repair(K,model);
  const prior=E(K,model,inputs),post=E(K,{lex:model.lex,predict:probe},inputs);
  if(JSON.stringify(prior)!==JSON.stringify(old.output))throw Error('frozen replay');
  const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  const fields={};
  for(const k of Object.keys(prior.countries.all)){
    const p=prior.countries.all[k],q=post.countries.all[k];
    fields[k]={n:q.n,before:p.full,after:q.full};
    if(k!=='country'&&!same(p,q))throw Error('structured regression '+k);
  }
  return {fixtures:checks(K,model),fields,oldReview:{
    geography:{unchanged:same(prior.geography,post.geography),before:prior.geography.absent.full,after:post.geography.absent.full},
    world:{unchanged:same(prior.world,post.world),before:prior.world.absent.full,after:post.world.absent.full}
  }};
}

function holdout(K,model,patch,external,previous,exposure){
  const {lex}=model,norm=K.words;
  const rows=JSON.parse(external),old=Object.values(JSON.parse(previous)),predict=patch.repair(K,model);
  if(!Array.isArray(rows)||!rows.length)throw Error('row array');
  const key=(city,country)=>JSON.stringify([norm(city),norm(country)]);
  const previousPairs=new Set(old.map(o=>key(o.capital,o.name)));
  const previousNames=new Set(old.map(o=>norm(o.capital)));
  function empty(){
    const stop=()=>({n:0,original:[0,0],patched:[0,0],loose:[0,0],changed:0,newWrong:0,canonical:0});
    return {n:0,phrases:[stop(),stop(),stop()],all3:0,oldChanged:0,invalid:0,oldInvalid:0,looseInvalid:0,newInvalid:0};
  }
  const result={rows:rows.length,missing:0,readme:0,echo:0,duplicate:0,
    all:empty(),primary:empty(),samePair:empty(),newPair:empty(),newCity:empty()};
  const seen=new Set();
  function evaluate(stats,country,positive,negative,control){
    stats.n++;
    const right=i=>!!i&&lex[i].type==='country'&&lex[i].aliases.some(n=>norm(n)===norm(country));
    let all=true;
    for(let j=0;j<positive.length;j++){
      const p=positive[j],z=stats.phrases[j];z.n++;
      for(const [arm,id] of [['original',p.prior],['patched',p.full],['loose',p.raw]]){
        if(id)z[arm][0]++;if(right(id))z[arm][1]++;
      }
      if(!right(p.full))all=false;
      if(right(p.full)&&norm(lex[p.full].aliases[0])===norm(country))z.canonical++;
      if(p.changed){z.changed++;if(!right(p.full))z.newWrong++}
    }
    if(all)stats.all3++;
    if(control.full!==control.prior)stats.oldChanged++;
    for(const p of negative){
      stats.invalid++;
      if(p.raw)stats.looseInvalid++;
      if(p.prior)stats.oldInvalid++;
      if(p.changed)stats.newInvalid++;
    }
  }
  for(const r of rows){
    if(!r||typeof r.country!=='string'||!(typeof r.city==='string'||r.city===null))throw Error('row schema');
    if(!r.city||!norm(r.city)||!norm(r.country)){result.missing++;continue}
    const s=r.city;
    const positive=['Name the country for which '+s+' is the capital.',
      'Please specify the nation of which '+s+' serves as the official capital.',
      'What is the name of the country in which '+s+' acts as the capital city?'].map(predict);
    const negative=['Could the nation of which '+s+' is the capital have changed?',
      'Name the country in which '+s+' could become the capital.',
      'Name the country for which the port near '+s+' is the capital.',
      'Name the country for which '+s+' is the capital of a province.',
      'Name the country for which '+s+' is the capital and give its official language.'].map(predict);
    const control=predict('Which country has '+s+' as its capital?');
    const k=key(s,r.country);
    if(seen.has(k))result.duplicate++;seen.add(k);
    const add=box=>evaluate(box,r.country,positive,negative,control);
    add(result.all);
    if(k===key(exposure.city,exposure.country)){result.readme++;continue}
    if((' '+norm(s)+' ').includes(' '+norm(r.country)+' ')){result.echo++;continue}
    add(result.primary);
    add(previousPairs.has(k)?result.samePair:result.newPair);
    if(!previousNames.has(norm(s)))add(result.newCity);
  }
  const x=result.primary;
  result.pass=x.n>=150&&x.oldChanged===0&&x.newInvalid===0&&x.phrases.every(z=>
      100*z.patched[1]>=65*x.n&&100*z.patched[1]>=94*z.patched[0]&&
      10*(z.patched[1]-z.original[1])>=3*x.n);
  return result;
}

function fixture(K,patch,run){
  const facts='QX|AS|Arcland|Fir Bay|XQQ|xz\nQY|EU|Farnor|Point Bay|XQQ|xz\n';
  const sys=K.system(facts,K.compile(facts).table);
  const a=run(K,sys,patch,JSON.stringify([{city:'Fir Bay',country:'Arcland'},
    {city:'Point Bay',country:'Farnor'},{city:'Green',country:'Green'},{city:null,country:'Amber'}]),
    JSON.stringify({QX:{capital:'Fir Bay',name:'Arcland'}}),{country:'Other',city:'Another'});
  if(a.primary.n!==2||a.primary.all3!==2||a.missing!==1||a.echo!==1||a.newCity.n!==1||
     a.newPair.n!==1||a.samePair.n!==1||a.primary.oldChanged||a.primary.newInvalid||a.pass)throw Error('fixture');
  return true;
}

if(typeof module!=='undefined'){
  module.exports={accept,checks,diagnose,repair,replay,holdout,fixture};
  if(require.main===module){
    const fs=require('node:fs'),crypto=require('node:crypto'),assert=require('node:assert/strict');
    const file=n=>fs.readFileSync(__dirname+'/'+n,'utf8');
    const sha=s=>crypto.createHash('sha256').update(s).digest('hex');
    const old=file('knowledge_frozen.sha256');
    assert.equal(sha(old),'573b90aa4b34ffbf69be4c489d7c81ad95e9b45d91e769f5fa0f60c879ab847b');
    for(const manifest of [old,file('knowledge_reverse.sha256')]){
      for(const line of manifest.trim().split('\n')){
        const [digest,n]=line.split('  ');
        assert.equal(sha(file(n)),digest,n);
      }
    }
    const get=(name,d)=>{
      const b=fs.readFileSync(name);
      assert.equal(b.length,d.bytes);
      assert.equal(crypto.createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex'),d.git_blob);
      return b.toString('utf8');
    };
    const K=require('./knowledge_bank.cjs'),E=require('./knowledge_score.cjs'),patch=module.exports;
    const F=file('knowledge_facts.txt'),model=K.system(F);
    const prior=require('./knowledge_sources.json'),extra=require('./knowledge_reverse_source.json');
    fixture(K,patch,holdout);
    if(process.argv[2]==='dev'){
      const inputs=prior.map((d,i)=>get(process.argv[i+3],d));
      const frozen=file('knowledge_first.json');
      assert.equal(sha(frozen),'080a44c46b6e86dced9c8341711cac3a21050aaf55e6fdca52ac403705b318c5');
      const first=JSON.parse(frozen);
      const result={diagnostics:diagnose(K,F,inputs,first),replay:replay(K,E,model,first,inputs)};
      assert.deepEqual(result,require('./knowledge_reverse_dev.json'));
      console.log(JSON.stringify(result));
    }else if(process.argv[2]==='hold'){
      const previous=get(process.argv[3],prior[2]),external=get(process.argv[4],extra);
      console.log(JSON.stringify(holdout(K,model,patch,external,previous,extra.readme_exposure)));
    }else throw Error('dev GEOGRAPHY WORLD COUNTRIES | hold COUNTRIES NEW_CAPITALS');
  }
}
