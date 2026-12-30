'use strict';
// Strict CSV (despite .tsv suffix). Preserve conversation, speaker and turn order.
function scan(s,limit=2048){
  const field=/(?:"((?:[^"]|"")*)"|([^"\r\n,]*))(,|\r\n|\r|\n)/y;
  const seq=[],uids=new Set(),ids=new Set();
  let cursor=0,previous='',duplicateUtteranceIds=0,records=0,embedded=0,used=0,blank=0;
  function next(){
    const r=[];
    for(;;){
      field.lastIndex=cursor;
      const match=field.exec(s);
      if(!match)throw Error('bad or partial CSV at row '+(records+1));
      cursor=field.lastIndex;
      r.push(match[2]===undefined?match[1].replace(/""/g,'"'):match[2]);
      if(match[3]!==',')return r;
    }
  }
  if(next().join('/')!=='conversationId/turnNumber/utteranceId/utterance/authorRole')throw Error('header');
  for(;;){
    const r=next();
    if(r.length===1&&r[0]===''){blank++;used=cursor;continue}
    const [id,k,u,t,role]=r;
    if(r.length!==5||!id||!u||!['customer','agent'].includes(role))throw Error('schema');
    if(id!==previous){
      if(ids.has(id)||k!=='0')throw Error('group continuity');
      if(seq.length===limit)break;
      ids.add(id);seq.push([]);previous=id;
    }
    const group=seq[seq.length-1];
    if(String(group.length)!==k)throw Error('turn order');
    if(uids.has(u))duplicateUtteranceIds++;
    uids.add(u);records++;
    group.push([role==='customer'?'U':'S',t]);
    if(/[\n\r]/.test(t))embedded++;
    used=cursor;
  }
  return {seq,records,duplicateUtteranceIds,embedded,blank,used:s.slice(0,used)};
}

// Use the frozen vocabulary and token boundaries. No future feature access in state classification.
const test=s=>new RegExp('\\b(?:'+s+')\\b');
const userEnd=test("thank(?:s| you)?|thx|bye|goodbye|that(?:'s| is) (?:it|all)|nothing else|no more|all i need|no further|have a (?:good|nice|great) (?:day|one|night)");
const closing=test("bye|goodbye|good bye|take care|have (?:a |an )?(?:nice|wonderful|good|great|lovely|pleasant|excellent|enjoyable) (?:day|one|trip|night|stay|evening|weekend|time|meal)|welcome|my pleasure|happy to help|glad (?:i|to)|thank(?:s| you) for|enjoy (?:your|the)|come back|see you");
const question=test("anything else|what (?:is|would|do|time|day)|would you|do you|can i|could you|shall i|how (?:many|can|may|about)|which (?:one|would)|let me know|is there");
const check=(ok,why)=>{if(!ok)throw Error(why)};
const round=x=>Number(x.toFixed(12));
const sum=a=>a.reduce((x,y)=>x+y,0);
const make=(n,f)=>Array.from({length:n},(_,i)=>f(i));
function annotate(group,a){
  // Count *ends* of user runs strictly to the right of each agent utterance.
  let future=0;
  const answers=new Map();
  for(let i=group.length-1;i>=0;i--){
    if(group[i][0]==='S')answers.set(i,[+(future>0),+(future>=3)]);
    else if(group[i+1]?.[0]!=='U')future++;
  }
  let seen=0,latest=0;
  const output=[];
  for(const [i,[r,t]] of group.entries()){
    const u=t.trim().toLowerCase().replace(/[\u2018\u2019]/g,"'").replace(/\s+/g,' ');
    if(r==='U'){
      if(group[i-1]?.[0]!=='U')seen++;
      latest=+userEnd.test(u);a.customer++;
      continue;
    }
    const c=(latest<<2)|(+closing.test(u)<<1)|+(question.test(u)||u.indexOf('?')!==-1);
    const [x,y]=answers.get(i);
    const z=4*c+[2,5,8].filter(b=>seen>=b).length;
    output.push({c,past:seen,x,y,z});
    a.contexts[c]++;a.events++;a.y1+=x;a.y3+=y;
    if(group[i-1]?.[0]==='S')a.adjacentAgent++;
  }
  check(future===seen,'run counts');a.runs+=seen;
  if(!output.length)a.noAgent++;
  if(!seen)a.noCustomer++;
  return output;
}
const names=['global','prior','transfer','fresh','light','carry','question','position','mix'];
const prior=[[10,11,3,8,5,9,1,4],[6,8,1,4,2,5,1,2]];
const empty=()=>({n:0,y:0,nll:0,br:0,miss:0,bin:Array(10).fill(0),ctx:Array(8).fill(0)});
const summary=m=>({n:m.n,y:m.y,nll:round(m.nll/m.n),brier:round(m.br/m.n),
  error:round(m.miss/m.n),ece:round(sum(m.bin.map(Math.abs))/m.n),context:round(sum(m.ctx.map(Math.abs))/m.n)});
function scores(groups,donor,sorted=false){
  const table=make(45,()=>[0,0,0]),cost=Array(8).fill(0);
  const forecast=(h,c,z,weights)=>{
    const addr=16*h+2*c;
    const p=prior[h][c]/12,b=(donor[addr]+prior[h][c])/(12+donor[addr]+donor[addr+1]);
    function post(index,mean,weight){
      const [n,n1,n3]=table[index];
      return ((h===0?n1:n3)+mean*weight)/(n+weight);
    }
    const light=post(c,b,16);
    const all=[post(44,prior[h][0]/12,12),p,b,post(c,p,12),light,post(c,b,128),
      post(40+(c&3),prior[h][c&3]/12,12),post(8+z,light,24)];
    all.push(sum(all.map((x,i)=>x*weights[i])));return all;
  };
  const checkpoint=()=>JSON.stringify({table,cost});
  function evaluate(block,learn){
    const rows=names.map(()=>[empty(),empty()]),dialogs=[];
    for(const turns of block){
      if(!turns.length)continue;
      const weights=cost.map(t=>Math.exp(Math.min(...cost)-t)),normalizer=sum(weights);
      const w=weights.map(t=>t/normalizer);
      const means=Array(9).fill(0), forCost=[];
      for(const {c,z,x,y,past} of turns){
        for(const h of [0,1]){
          const label=h?y:x;
          const probs=forecast(h,c,z,w);
          if(sorted&&learn)forCost.push({past,c,h,x,y,probs});
          probs.forEach((p,j)=>{
            check(p>0&&p<1,'probability');
            const a=rows[j][h],r=p-label,loss=-Math.log(label?p:1-p);
            a.n++;a.y+=label;a.nll+=loss;a.br+=r*r;a.miss+=+(+(p>=0.5)!==label);
            a.bin[Math.trunc(p*10)]+=r;a.ctx[c]+=r;
            means[j]+=loss/(2*turns.length);
          });
        }
      }
      dialogs.push(means);
      // No prediction uses label-sorted rows. Commit after all forecasts, and only in first half.
      if(learn){
        for(const {c,z,x,y} of turns){
          for(const i of [c,8+z,40+(c&3),44]){
            table[i][0]++;table[i][1]+=x;table[i][2]+=y;
          }
        }
        if(sorted){
          const totals=Array(8).fill(0);
          // Use the exact past count within a position bucket, as in the reference close.
          forCost.sort((a,b)=>a.c-b.c||a.past-b.past||a.x-b.x||a.y-b.y||a.h-b.h);
          for(const {x,y,h,probs} of forCost)for(let j=0;j<8;j++){
            const p=probs[j];totals[j]-=Math.log((h?y:x)?p:1-p)/(2*turns.length);
          }
          for(let j=0;j<8;j++)cost[j]+=totals[j];
        }else for(let j=0;j<8;j++)cost[j]+=means[j];
      }
    }
    const result={metrics:Object.fromEntries(names.map((name,i)=>[name,rows[i].map(summary)])),
       macro:Object.fromEntries(names.map((name,i)=>[name,round(sum(dialogs.map(m=>m[i]))/dialogs.length)]))};
    if(!learn){
      let seed=170119;
      const diffs=dialogs.map(a=>a[8]-a[7]);
      const draws=make(2048,()=>{
        let a=0;
        for(let j=0;j<diffs.length;j++){
          seed=(1664525*seed+1013904223)%(2**32);
          a+=diffs[Math.trunc((seed/(2**32))*diffs.length)];
        }
        return a/diffs.length;
      }).sort((a,b)=>a-b);
      result.interval=[round(draws[51]),round(draws[1996])];
      const regress=name=>[0,1].flatMap(h=>['prior','transfer','global'].flatMap(b=>{
        const t=result.metrics[name][h],s=result.metrics[b][h];
        return ['nll','brier','ece'].filter(m=>m==='ece'?t[m]>s[m]:t[m]>=s[m]).map(m=>[h?3:1,b,m]);
      }));
      result.positionFailures=regress('position');result.mixFailures=regress('mix');
    }
    return result;
  }
  const early=evaluate(groups.slice(0,1024),true),saved=checkpoint();
  const late=evaluate(groups.slice(1024),false);
  check(saved===checkpoint(),'frozen state');
  return {early,late,position:table.slice(8,40),contexts:table.slice(0,8),cost:cost.map(round)};
}
function independent(s,donor,hash,compare){
  const d=scan(s);
  const halves=make(2,()=>({events:0,customer:0,runs:0,adjacentAgent:0,noAgent:0,noCustomer:0,
    y1:0,y3:0,contexts:Array(8).fill(0)}));
  const groups=d.seq.map((g,i)=>annotate(g,halves[+(i>=1024)]));
  const canonical=d.seq.map(t=>JSON.stringify(t)),seed=new Set(canonical.slice(0,1024));
  const overlap=canonical.slice(1024).filter(x=>seed.has(x)).length;
  const metrics=scores(groups,donor),sorted=scores(groups,donor,true);
  const sortAgreement={early:JSON.stringify(metrics.early)===JSON.stringify(sorted.early),
    late:JSON.stringify(metrics.late)===JSON.stringify(sorted.late),position:JSON.stringify(metrics.position)===JSON.stringify(sorted.position),
    roundedCosts:JSON.stringify(metrics.cost)===JSON.stringify(sorted.cost)};
  const overlaps=d.seq.slice(1024).filter(g=>seed.has(JSON.stringify(g)));
  const overlapCounts=overlaps.map(g=>[g.length,g.filter(t=>t[0]==='U').length]);
  const out={prefix:hash(d.used),bytes:unescape(encodeURIComponent(d.used)).length,records:d.records,
    duplicateUtteranceIds:d.duplicateUtteranceIds,embedded:d.embedded,blank:d.blank,overlap,
    distinct:new Set(canonical).size,halves,...metrics,sortAgreement,overlapCounts};
  if(compare){
    const other=compare.parse(s);
    check(other.used===d.used&&other.groups.length===2048,'consumption');
    for(let i=0;i<groups.length;i++){
      check(canonical[i]===JSON.stringify(other.groups[i]),'ordered dialogue');
      const p=compare.project(other.groups[i]);
      check(p.length===groups[i].length,'event count');
      for(let j=0;j<p.length;j++)for(const k of ['c','past','x','y'])
        check(groups[i][j][k]===p[j][k],k+' parity');
    }
    out.checkedEvents=groups.reduce((n,g)=>n+g.length,0);
  }
  return out;
}

if(typeof module!=='undefined'&&require.main===module){
  const fs=require('node:fs'),crypto=require('node:crypto'),assert=require('node:assert/strict');
  const hash=s=>crypto.createHash('sha256').update(s).digest('hex');
  const manifest=fs.readFileSync(__dirname+'/dogo_frozen.sha256','utf8');
  assert.equal(hash(manifest),'dc67633591a70962cd8f0e0ca443a7c5057f714166cb26839a8f1cbdbd865920');
  for(const line of manifest.trim().split('\n')){
    const [sha,name]=line.split('  ');
    assert.equal(hash(fs.readFileSync(__dirname+'/'+name)),sha,name);
  }
  const domain=process.argv[2],path=process.argv[3];
  const expected=require('./dogo_reverse_results.json')[domain];
  assert.ok(expected&&path,'Pass DOMAIN and prefix file from the pinned Git blob');
  const source=fs.readFileSync(path,'utf8');
  const compare={parse:require('./dogo_eval.cjs').parse,project:require('./lifetime_model.cjs')().project};
  const result=independent(source,require('./lifetime_results.json').patch,hash,compare);
  assert.deepEqual(result,expected);
  console.log(JSON.stringify({domain,records:result.records,prefix:result.prefix,events:result.checkedEvents,failures:result.late.positionFailures,interval:result.late.interval}));
}
