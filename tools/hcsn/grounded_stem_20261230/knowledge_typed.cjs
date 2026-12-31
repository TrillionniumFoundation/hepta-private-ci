'use strict';
// Keep the legacy dictionary and the relation mask unchanged. New queries explicitly opt into a typed namespace.
function extend(K,F,extra){
  const {H,W,TYPE,DOMAIN,word,decode,edit,words}=K;
  const {lex,table}=K.compile(F);
  const fresh=Array(H+1).fill(null),records=extra.trim().split(/\r?\n/).map(line=>{
    const [iso,area,seat,...rest]=line.split('|');
    if(rest.length||!area||!seat||!['US','CA'].includes(iso))throw Error('schema');
    return {iso,area,seat};
  });
  const check=(x,label)=>{if(!x)throw Error(label)};
  const free=lex.map((x,i)=>i&&!x?i:0).filter(Boolean),map=new Map(),keys=[];
  const country=x=>lex.findIndex(y=>y?.type==='country'&&y.code===x);
  const key=(kind,name)=>kind+':'+words(name.split('/')[0]);
  for(const {area,seat} of records)keys.push(['area',area],['seat',seat]);
  for(const tag of ['state','province','territory'])keys.push(['tag',tag]);
  keys.sort(([a,x],[b,y])=>key(a,x)<key(b,y)?-1:key(a,x)>key(b,y)?1:0);
  const terms=new Map();
  for(const [kind,name] of keys){
    const k=key(kind,name);
    check(free.length&&!map.has(k),'lexical capacity or collision');
    const i=free.pop(),aliases=name.split('/');
    fresh[i]={kind,aliases};map.set(k,i);
    for(const n of aliases){
      const t=kind+':'+words(n);check(!terms.has(t),'ambiguous new alias');terms.set(t,i);
    }
  }
  const delta=[],heads=new Map();
  function put(i,r,j){
    check(i>0&&i<=H&&j>0&&j<=H&&lex[i]?.type!==DOMAIN[r]&&decode(table,i,r)===0,'old reservation');
    delta.push([i,r,0,j]);
  }
  for(const {iso,area,seat} of records){
    const i=map.get(key('area',area)),j=map.get(key('seat',seat)),p=country(iso);
    put(i,0,j);put(j,1,i);put(i,1,p);
    const tag=iso==='US'?'state':['Northwest Territories','Nunavut','Yukon'].includes(area)?'territory':'province';
    put(i,3,map.get(key('tag',tag)));
    if(heads.has(p))put(heads.get(p),2,i);else put(p,1,i);
    heads.set(p,i);
  }
  const {out,inverse}=edit(table,delta);
  function reader(T,guard=true){
    const path=(i,q)=>{
      if(!i)return 0;
      const is=(i,t)=>fresh[i]?.kind===t||lex[i]?.type===t;
      for(const [a,r,b] of q){
        if(!is(i,a))return 0;
        i=decode(T,i,r);
        if(!is(i,b))return 0;
      }
      return i;
    };
    const down=['area',0,'seat'],up=['seat',1,'area'],owner=['area',1,'country'],capital=['country',0,'city'];
    function ask(q){
      const s=words(q);
      const patterns=[
        [/^(?:what is|name) the capital of (?:the )?(?:state|province|territory) of (.+)$/,'area',[down]],
        [/^(.+) is the capital of (?:which|what) (?:state|province|territory)$/,'seat',[up]],
        [/^(?:which|what) country contains the (?:state|province|territory) of (.+)$/,'area',[owner]],
        [/^name the national capital of the country whose regional capital is (.+)$/,'seat',[up,owner,capital]]
      ];
      for(const [r,t,p] of patterns){
        const m=r.exec(s);if(!m)continue;
        const i=terms.get(t+':'+m[1]);
        const role=/\b(state|province|territory)\b/.exec(s);
        if(role&&guard){
          const a=t==='area'?i:path(i,[up]),tag=path(a,[['area',3,'tag']]);
          if(!tag||fresh[tag].aliases[0]!==role[1])return [];
        }
        const v=path(i,p);
        return v?(fresh[v]||lex[v]).aliases:[];
      }
      return [];
    }
    function members(code){
      const p=country(code),a=new Set();
      let i=path(p,[['country',1,'area']]);
      while(i){
        check(!a.has(i)&&path(i,[owner])===p,'list');a.add(i);
        const j=decode(T,i,2);check(!j||fresh[j]?.kind==='area','link');i=j;
      }
      return [...a];
    }
    return {ask,members};
  }
  return {table,lex,out,delta,inverse,reader,fresh};
}
function develop(K,F,extra){
  const {lex,table,out,delta,inverse,reader,fresh}=extend(K,F,extra);
  const {H,DOMAIN,decode,edit,words,traverse,sweep}=K;
  const check=(v,k)=>{if(!v)throw Error(k)};
  const sum=x=>x.reduce((a,b)=>a+b,0);
  const equal=(a,b)=>a.length===b.length&&a.every((v,i)=>v===b[i]);
  const round=a=>Number(a.toFixed(12));
  const saturation=[];let reserved=0,legacy=0;
  for(let i=1;i<=H;i++)for(let r=0;r<7;r++){
    if(lex[i]?.type===DOMAIN[r]){reserved++;if(decode(table,i,r))legacy++}
    else{
      check(!decode(table,i,r),'unused');
      saturation.push([i,r,0,(103*i+41*r)%H+1]);
    }
  }
  // A capacity control only. Synthetic IDs in all non-reserved locations have no task semantics.
  const filled=edit(table,saturation).out;
  const stats=[];
  for(const T of [out,filled]){
    const {observed,maxError,maxRowSum}=sweep(T);
    let changed=0,legalMismatch=0,rawChanges=0;
    for(let i=1;i<=H;i++)for(let r=0;r<7;r++){
      if(traverse(lex,table,i,[r])!==traverse(lex,observed,i,[r]))legalMismatch++;
      if(decode(table,i,r)!==decode(observed,i,r))rawChanges++;
    }
    for(let i=0;i<T.length;i++)if(T[i]!==table[i])changed++;
    check(legalMismatch===0&&rawChanges===(T===out?delta:saturation).length,'legacy typed equality');
    stats.push({changed,rawChanges,legalMismatch,maxError:round(maxError),maxRowSum:round(maxRowSum)});
  }
  const recovered=edit(out,inverse).out;
  check(equal(recovered,table)&&equal(edit(table,delta.slice().reverse()).out,out),'roundtrip');
  let stale=false;try{edit(out,delta)}catch{stale=true}check(stale,'stale');
  const child=reader(out),base=reader(table),unguarded=reader(out,false);
  const count=code=>child.members(code).length;
  check(count('US')===50&&count('CA')===13&&base.members('US').length===0,'list');
  let tests=0,oldAnswered=0,collisions=0,typeNegatives=0,unguardedWrong=0;
  const names=new Set(lex.flatMap(x=>x?x.aliases.map(words):[]));
  for(const x of fresh)if(x&&x.aliases.some(s=>names.has(words(s))))collisions++;
  for(const [i,line] of extra.trim().split(/\r?\n/).entries()){
    const [code,area,seat]=line.split('|'),q=seat.split('/')[0];
    const label=code==='US'?'state':i>=60?'territory':'province';
    const checks=[
      ['What is the capital of the '+label+' of '+area+'?',q],
      [q+' is the capital of which '+label+'?',area],
      ['Which country contains the '+label+' of '+area+'?',code==='US'?'United States':'Canada'],
      ['Name the national capital of the country whose regional capital is '+q+'?',code==='US'?'Washington DC':'Ottawa']
    ];
    for(const mismatch of ['state','province','territory'])if(label!==mismatch){
      for(const [query] of checks.slice(0,3)){
        check(!child.ask(query.replace(label,mismatch)).length,'wrong role admitted');typeNegatives++;
        unguardedWrong+=Number(unguarded.ask(query.replace(label,mismatch)).length>0);
      }
    }
    for(const [query,expected] of checks){
      const v=child.ask(query);check(v.includes(expected),'composition');
      tests++;oldAnswered+=Number(base.ask(query).length>0);
    }
  }
  // The original parser never sees fresh. A merged surface dictionary can turn an existing answer into a refusal.
  const join=lex.map((x,i)=>x||(fresh[i]?{aliases:fresh[i].aliases,type:fresh[i].kind==='area'?'country':'city'}:null));
  const text='What is the capital of Georgia?';
  const before=K.reader(lex)(text),after=K.reader(join)(text);
  check(before!==null&&after===null,'ambiguous routing');
  return {legacy:lex.filter(Boolean).length,reserved,legacyWords:legacy,available:saturation.length,
    extraNodes:fresh.filter(Boolean).length,extraWords:delta.length,
    changedF32Bytes:sum(delta.map(()=>11))*4,US:count('US'),CA:count('CA'),
    cases:tests,typeNegatives,unguardedWrong,baseSideAnswers:oldAnswered,aliasesInCommon:collisions,mergedReaderLosesAnswer:true,
    rollback:true,staleRejected:true,extension:stats[0],capacityOnly:stats[1]};
}
function trial(K,F,extra,external){
  const a=extend(K,F,extra),read=a.reader(K.sweep(a.out).observed),words=K.words,seen=new Set();
  const rows=external.replace(/^\uFEFF/,'').trimEnd().split(/\r?\n/);
  const dequote=s=>s.trim().replace(/^"(.*)"$/,'$1').replace(/""/g,'"');
  const names=rows.map(s=>s.split(',').map(dequote));
  if(names[0].map(words).join('|')==='state|capital')names.shift();
  const result={n:0,forward:0,inverse:0,both:0,empty:0,legacyForward:0,legacyInverse:0};
  const old=a.reader(a.table);
  for(const [region,capital,...rest] of names){
    const id=words(region);
    if(rest.length||!id||!capital||!words(capital)||seen.has(id))throw Error('duplicate or malformed');
    seen.add(id);result.n++;
    const q='Name the capital of the state of '+region+'?',p=capital+' is the capital of what state?';
    const f=read.ask(q),r=read.ask(p),yes=f.map(words).includes(words(capital)),inv=r.map(words).includes(id);
    if(!f.length||!r.length)result.empty++;
    result.forward+=Number(yes);result.inverse+=Number(inv);result.both+=Number(yes&&inv);
    result.legacyForward+=Number(old.ask(q).map(words).includes(words(capital)));
    result.legacyInverse+=Number(old.ask(p).map(words).includes(id));
  }
  result.pass=result.n===50&&result.both===50;
  return result;
}
if(typeof module!=='undefined')module.exports={extend,develop,trial};

if(typeof module!=='undefined'&&require.main===module){
  const fs=require('node:fs'),assert=require('node:assert/strict'),crypto=require('node:crypto');
  const get=k=>fs.readFileSync(__dirname+'/'+k,'utf8');
  const hash=x=>crypto.createHash('sha256').update(x).digest('hex');
  const first=get('knowledge_frozen.sha256');
  assert.equal(hash(first),'573b90aa4b34ffbf69be4c489d7c81ad95e9b45d91e769f5fa0f60c879ab847b');
  for(const manifest of [first,get('knowledge_typed.sha256')]){
    for(const line of manifest.trim().split('\n')){
      const [sha,n]=line.split('  ');assert.equal(hash(get(n)),sha,n);
    }
  }
  const K=require('./knowledge_bank.cjs'),F=get('knowledge_facts.txt'),extra=get('knowledge_typed.txt');
  if(process.argv[2]==='dev'){
    const result=develop(K,F,extra);
    assert.deepEqual(result,require('./knowledge_typed_dev.json'));
    console.log(JSON.stringify(result));
  }else if(process.argv[2]==='export'){
    const table=extend(K,F,extra).out;
    fs.writeFileSync(process.argv[3],table,{flag:'wx'});
  }else if(process.argv[2]==='hold'){
    const src=require('./knowledge_typed_source.json'),raw=fs.readFileSync(process.argv[3]);
    assert.equal(raw.length,src.bytes);
    assert.equal(crypto.createHash('sha1').update('blob '+raw.length+'\0').update(raw).digest('hex'),src.git_blob);
    console.log(JSON.stringify(trial(K,F,extra,raw.toString('utf8'))));
  }else throw Error('dev | export NEW_BINARY | hold ORIGINAL_CSV');
}
