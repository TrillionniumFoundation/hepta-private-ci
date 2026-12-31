#!/usr/bin/env node
'use strict';
const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const {createHash}=require('node:crypto');
const sha=b=>createHash('sha256').update(b).digest('hex');
const check=(x,label)=>{if(!x)throw Error(label)};
const W='0845078a290b48e3149ab8639966824110a251db4e06fc144c06ebb534af23be';
const F='c3d18f552d83382cd4b6b21127adbbfe38e7f8618ddc979fb5404f2df07d0a75';
function inputs(root) {
  const a=readFileSync(join(root,'seattle-weather.csv'),'utf8');
  const b=readFileSync(join(root,'en.1.json'),'utf8');
  check(sha(a)===W && sha(b)===F,'input digest');
  const w=a.trimEnd().split(/\r?\n/).slice(1).map(row=>row.split(',')[0]);
  const f=JSON.parse(b).matches.map(row=>row.date);
  check([...w,...f].every(s=>/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(s)),'ISO');
  return {weather:w,fixtures:f};
}
const plain=['fixed','abstain','count','last','flip','positive','negative','adaptive'];
const flags=['metadata','wrong_metadata'];
const random=[...plain,...flags,'known_h'], mixed=[...plain,...flags,'year_cache'];
const calendarDays=y=>[0,31,y%4===0&&(y%100!==0||y%400===0)?29:28,31,30,31,30,31,31,30,31,30,31];
const pad=i=>String(i).padStart(2,'0');
function parse(line) {
  const match=/^([0-9]{2})\/([0-9]{2})\/([0-9]{4})$/.exec(line);
  if(!match || line.length!==10)return {type:'invalid'};
  const [_,a,b,y]=match, days=calendarDays(Number(y));
  const valid=(d,m)=>y!=='0000'&&+d>0&&+d<=days[+m];
  const plus=valid(a,b)?y+'-'+b+'-'+a:null;
  const minus=valid(b,a)?y+'-'+a+'-'+b:null;
  if(!plus&&!minus)return {type:'invalid'};
  if(plus===minus)return {type:'same',value:plus};
  if(plus&&minus)return {type:'conflict',plus,minus,year:y};
  return {type:'unique',value:plus||minus,evidence:plus?1:-1,year:y};
}
function format(iso,side) {
  const [y,m,d]=iso.split('-');
  return (side===1?d+'/'+m:m+'/'+d)+'/'+y;
}
const blank=()=>({unique:0,same:0,conflict:0,invalid:0});
const clip=x=>Math.max(-3,Math.min(3,x));
function decisions(d,g,last,age,side,h,cache=0) {
  const flipped=age%2===0?last:-last;
  return [1,0,Math.abs(d)>=2?Math.sign(d):0,last,flipped,
          age<=2?last:0,age<=2?flipped:0,
          age>2?0:age===2?last:Math.abs(g)>=2?Math.sign(g)*last:0,
          side,-side,
          h===null?cache:(h===4||((h===1||h===7)&&age>2)?0:h>4?flipped:last)];
}
function update(d,g,last,age,s) {
  return [clip(d+s),last!==0&&age%2===1?clip(g+s*last):g,s];
}
const choose=(v,s)=>v.type==='conflict'?(s===1?v.plus:s===-1?v.minus:null):v.value||null;
function rational(n,d) {
  n=BigInt(n);d=BigInt(d);
  let a=n,b=d;
  while(b){const c=a%b;a=b;b=c}
  return String(n/a)+'/'+String(d/a);
}
function calendar() {
  const k=blank();
  for(let y=2000;y<2400;y++){
    const days=calendarDays(y);
    for(let m=1;m<=12;m++)for(let d=1;d<=days[m];d++){
      const iso=y+'-'+pad(m)+'-'+pad(d);
      const x=parse(format(iso,1)),z=parse(format(iso,-1));
      check(x.type===z.type&&choose(x,1)===iso&&choose(z,-1)===iso,'calendar inverse');
      k[x.type]++;
    }
  }
  const N=146097n,A=BigInt(k.conflict),R=BigInt(k.unique),U=N-R;
  check(A===52800n&&R===88497n&&k.same===4800,'period');
  const optimal={};
  for(const h of [0,1,4,7,8]){
    const q=BigInt(Math.abs(4-h));
    optimal[h]={forced:rational(A*(4n-q),2n*(4n*N-q*U)),
      abstain:q===4n?'0/1':q===0n?rational(A,4n*N):rational(A*(4n*R*N+7n*R*U+8n*U*U),32n*N*N*N)};
  }
  for(const [s,t] of [['29/02/1900','invalid'],['29/02/2000','unique'],['05/05/2020','same'],
    ['01/02/2014','conflict'],['1/2/2014','invalid'],['2014-02-01','invalid'],['31/04/2020','invalid']])
    check(parse(s).type===t,'boundary '+s);
  return {counts:k,optimal};
}

const PROTOCOL='d61825f3bafdb645764b203ee67fbcac854c5d76';
const blankScores=methods=>methods.map(()=>[0n,0n,0n]);
const clip9=(n,d)=>Number((n*1000000000n)/d);
function report(totals,n,D,methods) {
  return Object.fromEntries(methods.map((key,i)=>{
    const [correct,wrong,reject]=totals[i];
    check(correct+wrong+reject===BigInt(n)*D,'accounting '+key);
    const cost=wrong*4n+reject;
    return [key,[clip9(correct,D),clip9(wrong,D),clip9(reject,D),clip9(cost,4n*D),clip9(cost,4n*D*BigInt(n))]];
  }));
}
function exact(rows,h) {
  const n=rows.length,D=2n*8n**BigInt(n-1),totals=blankScores(random),counts=blank();
  const H=BigInt(h);
  const add=(m,s,d,g,l,v)=>{
    if(!v)return;
    const key=(((s+1)*7+d+3)*7+g+3)*3+l+1;
    if(m.has(key))m.get(key).mass+=v;
    else m.set(key,{s,d,g,l,mass:v});
  };
  let states=new Map(),age=0;
  for(const s of [-1,1])add(states,s,0,0,0,D/2n);
  for(let i=0;i<n;i++){
    const iso=rows[i],left=parse(format(iso,1)),right=parse(format(iso,-1));
    check(left.type===right.type&&choose(left,1)===iso&&choose(right,-1)===iso,'ISO roundtrip');
    counts[left.type]++;
    const next=new Map();
    if(left.type!=='conflict')for(const tally of totals)tally[0]+=D;
    for(const st of states.values()) {
      const {s,mass}=st;
      let {d,g,l}=st;
      const v=s===1?left:right;
      if(v.type==='conflict') {
        const answer=decisions(d,g,l,age,s,h);
        for(let j=0;j<answer.length;j++) {
          const out=choose(v,answer[j]);
          totals[j][out===null?2:out===iso?0:1]+=mass;
        }
      }
      if(v.type==='unique') [d,g,l]=update(d,g,l,age,v.evidence);
      if(i+1<n) {
        check(mass%8n===0n,'exact transition');
        const redirected=mass/8n*H;
        add(next,s,d,g,l,mass-redirected);
        add(next,-s,d,g,l,redirected);
      }
    }
    if(i+1<n)check([...next.values()].reduce((a,v)=>a+v.mass,0n)===D,'chain mass');
    states=next;
    age=left.type==='unique'?1:age+1;
  }
  return {n,D,totals,report:{rows:n,counts,metrics:report(totals,n,D,random)}};
}
function cross(rows,orientation,mode) {
  let d=0,g=0,l=0,age=0;
  const years=new Map(),counts=blank(),totals=blankScores(mixed),records=[];
  for(let i=0;i<rows.length;i++){
    const [original,source]=rows[i],s=source*orientation;
    const iso=mode==='mask'?'2000'+original.slice(4):original;
    let line=format(iso,s);
    if(mode==='damage'&&(i+1)%29===0)line='31/02/'+iso.slice(0,4);
    if(mode==='damage'&&(i+1)%31===0)line=iso;
    const v=parse(line);
    counts[v.type]++;
    const answer=decisions(d,g,l,age,s,null,years.get(v.year)||0);
    records.push(answer.map((a,j)=>{
      const out=choose(v,a);
      totals[j][out===null?2:out===iso?0:1]++;
      return out||'-';
    }).join(','));
    if(v.type==='unique') {
      [d,g,l]=update(d,g,l,age,v.evidence);
      years.set(v.year,v.evidence);
      age=1;
    }else age++;
  }
  return {rows:rows.length,counts,metrics:report(totals,rows.length,1n,mixed),
    normalized_sha256:sha(records.join('\n')+'\n')};
}
function dates(data) {
  const scores=plain.map(()=>[]), experiments={}, historical={};
  for(const [label,rows] of Object.entries(data)) {
    experiments[label]={};
    for(const h of [0,1,4,7,8]) {
      const e=exact(rows,h);
      experiments[label][h]=e.report;
      for(let j=0;j<plain.length;j++){
        const t=e.totals[j];
        scores[j].push(t[1]*4n+t[2]);
      }
    }
  }
  const strict={};
  for(let j=0;j<plain.length;j++)strict[plain[j]]=plain.filter((_,k)=>
    scores[j].every((x,i)=>x<scores[k][i]));
  const w=data.weather.map(s=>[s,1]), f=data.fixtures.map(s=>[s,-1]);
  const weave=[];
  for(let j=0;j<Math.max(w.length,f.length);j++) {
    if(j<w.length)weave.push(w[j]);
    if(j<f.length)weave.push(f[j]);
  }
  for(const [layout,rows] of Object.entries({WF:[...w,...f],FW:[...f,...w],weave}))
    for(const side of [1,-1])for(const mode of ['raw','mask','damage'])
      historical[[layout,side,mode].join('/')]=cross(rows,side,mode);
  return {schema:'hepta.route.dates.v1',protocol:PROTOCOL,weather_sha256:W,fixtures_sha256:F,
    unit:'counts and losses multiplied by 1e9, rounded down',calendar:calendar(),
    experiments,strict,historical};
}
if(require.main===module) {
  const root=process.argv[2]||__dirname;
  process.stdout.write(JSON.stringify(dates(inputs(root)))+'\n');
}
