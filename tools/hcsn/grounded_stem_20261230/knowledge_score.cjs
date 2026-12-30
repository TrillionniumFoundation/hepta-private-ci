'use strict';
// No grading data flows into system construction, parsing or prediction.
function evaluate(K,model,inputs){
  const {words,cue}=K,{lex,predict}=model;
  const arms=['full','raw','single','majority','shift'];
  function empty(){
    return {n:0,planned:[0,0,0],...Object.fromEntries(arms.map(n=>[n,{given:0,right:0,canonical:0}]))};
  }
  function grade(box,p,match){
    box.n++;box.planned[p.hops]++;
    for(const arm of arms)if(p[arm]){
      const [right,first]=match(lex[p[arm]]);
      box[arm].given++;box[arm].right+=Number(right);box[arm].canonical+=Number(first);
    }
  }
  function text(value){
    const decode={amp:'&',lt:'<',gt:'>',apos:"'",quot:'"',nbsp:' '};
    return value.replace(/&(amp|lt|gt|apos|quot|nbsp);/g,(_,key)=>decode[key])
      .replace(/&#(x[0-9a-f]+|\d+);/gi,(s,n)=>{
        const k=n.startsWith('x')?parseInt(n.slice(1),16):Number(n);
        return k>=0&&k<=1114111?String.fromCodePoint(k):s;
      });
  }
  function trivia(s){
    const records=s.replace(/^\uFEFF/,'').split(/^#Q[ \t]*/m).slice(1);
    if(!records.length)throw Error('no questions');
    const all=empty(),trigger=empty(),absent=empty(),two=empty(),first=new Set();
    let malformed=0,duplicate=0;
    for(const block of records){
      const lines=block.split(/\r?\n/),q=text(lines[0].trim());
      const p=predict(q);
      const labels=lines.slice(1).filter(s=>/^\s*\^/.test(s)).map(s=>words(text(s.replace(/^\s*\^\s*/,''))));
      const gold=labels.length===1&&labels[0]&&words(q)?labels[0]:null;
      if(!gold)malformed++;
      const key=words(q);if(first.has(key))duplicate++;first.add(key);
      const score=e=>[!!gold&&e.aliases.some(a=>words(a)===gold),!!gold&&words(e.aliases[0])===gold];
      grade(all,p,score);
      if(cue.test(key)){
        grade(trigger,p,score);
        if(gold&&!(' '+key+' ').includes(' '+gold+' '))grade(absent,p,score);
      }
      if(p.hops===2)grade(two,p,score);
    }
    const a=absent.full;
    return {malformed,duplicate,all,trigger,absent,two,
      pass:malformed===0&&a.given>=20&&a.right*10>=a.given*7&&a.right*5>=absent.n&&a.right>absent.majority.right&&a.right>absent.shift.right};
  }
  function structured(s){
    const obj=JSON.parse(s);
    if(!obj||Array.isArray(obj)||typeof obj!=='object')throw Error('country schema');
    const strata=['capital','country','region','currency','language','city_region','city_currency','city_language'];
    const create=()=>Object.fromEntries(strata.map(k=>[k,empty()]));
    const all=create(),overlap=create(),cross=empty(),missing={},codes=new Set(lex.filter(x=>x?.type==='country').map(x=>x.code));
    let shared=0;
    for(const [iso,v] of Object.entries(obj)){
      if(!/^[A-Z]{2}$/.test(iso)||typeof v.name!=='string'||typeof v.capital!=='string'||typeof v.continent!=='string')throw Error('country fields');
      const list=x=>Array.isArray(x)?x:typeof x==='string'?x.split(/[,;\s]+/):[];
      const currencies=list(v.currency).filter(Boolean),languages=list(v.languages).filter(Boolean);
      if(codes.has(iso))shared++;
      function ask(key,entity,q,type,refs){
        if(!entity.trim()||!refs.length||!refs[0]){missing[key]=(missing[key]||0)+1;return}
        const p=predict(q);
        if(key.startsWith('city_')){
          if(p.hops!==2)for(const a of ['full','single','majority','shift'])p[a]=0;
          if(p.rawHops!==2)p.raw=0;
        }
        function score(e){
          const right=e.type===type&&(type==='city'?e.aliases.some(t=>words(t)===words(refs[0])):refs.includes(e.code));
          return [right,right&&(type!=='city'||words(e.aliases[0])===words(refs[0]))];
        }
        grade(all[key],p,score);
        if(codes.has(iso))grade(overlap[key],p,score);
        if(key.startsWith('city_'))grade(cross,p,score);
      }
      const n=v.name,c=v.capital;
      ask('capital',n,'Which city is the capital of '+n+'?','city',[c]);
      ask('country',c,'Name the country for which '+c+' is the capital.','country',[iso]);
      ask('region',n,'On which continent is '+n+'?','region',[v.continent]);
      ask('currency',n,'Give a currency code for '+n+'.','money',currencies);
      ask('language',n,'Name a language spoken in '+n+'.','language',languages);
      ask('city_region',c,'Identify the continent of the country whose capital is '+c+'.','region',[v.continent]);
      ask('city_currency',c,'I am in '+c+'. Tell me a currency code for its country.','money',currencies);
      ask('city_language',c,'Which language can I hear in the country with '+c+' as its capital?','language',languages);
    }
    // A country/city homonym or a missed city must not be credited as a two-hop inference.
    return {countries:Object.keys(obj).length,shared,missing,all,overlap,cross,
      pass:['city_region','city_currency','city_language'].every(k=>{
        const a=all[k];
        return a.n>0&&a.full.right*10>=7*a.n&&4*(a.full.right-a.majority.right)>=a.n&&a.full.right>a.shift.right;
      })};
  }
  const geography=trivia(inputs[0]),world=trivia(inputs[1]),countries=structured(inputs[2]);
  return {geography,world,countries,pass:geography.pass&&world.pass&&countries.pass};
}
if(typeof module!=='undefined')module.exports=evaluate;
