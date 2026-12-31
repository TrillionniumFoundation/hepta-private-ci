'use strict';
// Offline upper bounds. No record or label is used to change a prediction.
function analyze(K,model,T,src,locked){
  const {lex}=model,{words,traverse,cue}=K;
  const clean=s=>words(s.replace(/['’]s\b/gi,''));
  const lookup=new Map(),geographic=new Map();
  let width=0;
  for(const [i,x] of lex.entries())if(x){
    for(const name of x.aliases){
      const a=clean(name);
      width=Math.max(width,a.split(' ').length);
      for(const m of ['city','country'].includes(x.type)?[lookup,geographic]:[lookup]){
        if(!m.has(a))m.set(a,new Set());m.get(a).add(i);
      }
    }
  }
  function anchors(q){
    const tokens=clean(q).split(' '),spans=[],geo=new Set(),any=new Set();
    let next=0;
    for(let j=0;j<tokens.length;j++)for(let n=Math.min(width,tokens.length-j);n;n--){
      const key=tokens.slice(j,j+n).join(' ');
      if(lookup.has(key))for(const i of lookup.get(key))any.add(i);
      if(geographic.has(key)){
        const ids=geographic.get(key);
        for(const i of ids)geo.add(i);
        if(j>=next){spans.push(...ids);next=j+n}
      }
    }
    return {geo,any,one:spans.length===1?spans[0]:0};
  }
  const allowed=[[0],[1],[2],[3],[4],[1,2],[1,3],[1,4]];
  const memo=new Map();
  function space(i){
    if(memo.has(i))return memo.get(i);
    const exact=new Set(),closure=new Set(),processed=new Set(),todo=[i];
    for(const path of allowed){
      const v=traverse(lex,T,i,path);if(v)exact.add(v);
    }
    while(todo.length){
      const x=todo.pop();if(processed.has(x))continue;processed.add(x);
      for(let r=0;r<7;r++){
        const v=traverse(lex,T,x,[r]);if(v&&!closure.has(v)){closure.add(v);todo.push(v)}
      }
    }
    const result={exact,closure};memo.set(i,result);return result;
  }
  const html=s=>s.replace(/&(amp|lt|gt|apos|quot|nbsp);/g,(_,k)=>({amp:'&',lt:'<',gt:'>',apos:"'",quot:'"',nbsp:' '})[k])
    .replace(/&#(x[0-9a-f]+|\d+);/gi,(s,n)=>{
      const k=n.startsWith('x')?parseInt(n.slice(1),16):Number(n);
      return k>=0&&k<=1114111?String.fromCodePoint(k):s;
    });
  const r={n:0,attempts:0,correct:0,planned:0,plannedExact:0,unique:0,
    uniqueExact:0,uniqueClosure:0,anyGeoExact:0,anyGeoClosure:0,anyAliasClosure:0,
    renderable:0,blockedCorrect:0,blockedWrong:0,
    recoverableRefusals:0,recoverableErrors:0};
  const strict=K.reader(lex),loose=K.reader(lex,false);
  for(const group of src.split(/^#Q[ \t]*/m).slice(1)){
    const lines=group.split(/\r?\n/),q=html(lines.shift().trim()),v=words(q);
    if(!cue.test(v))continue;
    const {geo,any,one}=anchors(q),p=model.predict(q),old=strict(q),soft=loose(q);
    for(const plan of [old,soft])if(plan){
      if(plan[0]!==one||!allowed.some(z=>String(z)===String(plan[1])))throw Error('starting schema');
    }
    // Every term above is independent of label access.
    const gold=lines.filter(x=>/^\s*\^/.test(x)).map(x=>words(html(x.replace(/^\s*\^\s*/,''))));
    if(!v||gold.length!==1||!gold[0]||(' '+v+' ').includes(' '+gold[0]+' '))continue;
    const answers=new Set();
    lex.forEach((x,i)=>{if(x&&x.aliases.some(a=>words(a)===gold[0]))answers.add(i)});
    const reach=(ids,kind)=>[...ids].some(i=>[...answers].some(y=>space(i)[kind].has(y)));
    const ok=answers.has(p.full),possible=one!==0&&reach([one],'exact');
    if((ok||answers.has(p.raw))&&!possible)throw Error('upper bound');
    r.n++;r.attempts+=+!!p.full;r.correct+=+ok;r.planned+=+!!old;r.plannedExact+=+(!!old&&possible);
    r.unique+=+!!one;r.uniqueExact+=+possible;
    r.uniqueClosure+=+(!!one&&reach([one],'closure'));
    r.anyGeoExact+=+reach(geo,'exact');r.anyGeoClosure+=+reach(geo,'closure');
    r.anyAliasClosure+=+reach(any,'closure');r.renderable+=+(answers.size>0);
    if(p.raw&&!p.full){if(answers.has(p.raw))r.blockedCorrect++;else r.blockedWrong++}
    if(!p.full&&possible)r.recoverableRefusals++;
    if(p.full&&!ok&&possible)r.recoverableErrors++;
  }
  const a=locked.absent;
  if(r.n!==a.n||r.correct!==a.full.right||r.attempts!==a.full.given||
      r.uniqueExact!==r.correct+r.recoverableRefusals+r.recoverableErrors)throw Error('count parity');
  return r;
}
if(typeof module!=='undefined')module.exports=analyze;

if(typeof module!=='undefined'&&require.main===module){
  const fs=require('node:fs'),crypto=require('node:crypto'),assert=require('node:assert/strict');
  const file=n=>fs.readFileSync(__dirname+'/'+n,'utf8');
  const hash=s=>crypto.createHash('sha256').update(s).digest('hex');
  const fixed=file('knowledge_frozen.sha256');
  assert.equal(hash(fixed),'573b90aa4b34ffbf69be4c489d7c81ad95e9b45d91e769f5fa0f60c879ab847b');
  for(const manifest of [fixed,file('knowledge_reach.sha256')]){
    for(const line of manifest.trim().split('\n')){
      const [sha,name]=line.split('  ');assert.equal(hash(file(name)),sha,name);
    }
  }
  const first=file('knowledge_first.json');
  assert.equal(hash(first),'080a44c46b6e86dced9c8341711cac3a21050aaf55e6fdca52ac403705b318c5');
  const source=require('./knowledge_sources.json'),locked=JSON.parse(first).output;
  const K=require('./knowledge_bank.cjs'),facts=file('knowledge_facts.txt');
  const model=K.system(facts),T=K.compile(facts).table,result={};
  for(const [i,name] of ['geography','world'].entries()){
    const b=fs.readFileSync(process.argv[2+i]);
    assert.equal(source[i].bytes,b.length);
    const id=crypto.createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex');
    assert.equal(id,source[i].git_blob);
    result[name]=analyze(K,model,T,b.toString('utf8'),locked[name]);
  }
  assert.deepEqual(result,require('./knowledge_reach.json'));
  console.log(JSON.stringify(result));
}
