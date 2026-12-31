'use strict';
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const hash=bytes=>crypto.createHash('sha256').update(bytes).digest('hex');
const data=fs.readFileSync(path.join(__dirname,'evidence_bind_weights.json'));
const weightHash=hash(data);
if(weightHash!=='91a341b8a1c6adf15e5af41aee5e854193aee3f86a2cf475ccdd1587bbf794c7')throw Error('weights changed');
const W=JSON.parse(data.toString('utf8'));

const TAU=2**-24;
const names=['stem','fixed_ready','linear','gated','bilinear','slots'];
const clamp=x=>Math.max(0,Math.min(1,x));
const dot=(a,v)=>a.reduce((s,c,i)=>s+c*v[i],0);
const mv=(m,v,b)=>m.map((row,i)=>dot(row,v)+(b?b[i]:0));
const decode=z=>Math.abs(z)<=TAU?0:Math.sign(z);
const fresh=()=>({a:[.5,.5,.5,.5],b:[.5,.5,.5,.5],mem:[.5,.5,.5,.5]});
const core=W.core;
function affine(site,x){return mv(core[site+'.weight'],x,core[site+'.bias'])}
function flow(d,t) {
  const dt=.02+.98/(1+Math.exp(-t)),r=.825-d,y=Math.max(r,0),z=Math.exp(-y),gap=-Math.expm1(-y);
  const call=clamp(gap**2*((469/2474)*(2+z)+(2944/11133)*(3+2*z+z*z))+(640/3711)*(y*Math.exp(-4*y)-gap));
  const put=(1+3*y)*Math.exp(-3*y),h=r<0?1-.375*Math.exp(2*r):(.625+.5*y)*z*z;
  const l=.5+h,e=.5/l,A=Math.exp(-l*dt),B=Math.exp(-.75*dt),s=Math.abs(l-.75)*dt;
  const g=.1875*h*dt*Math.exp(-Math.min(l,.75)*dt)*(s===0?1:-Math.expm1(-s)/s);
  return {A,B,g,ra:-Math.expm1(-l*dt)*e,rb:-Math.expm1(-.75*dt)*(3*call+9*put+4*e*h)/16-g*e};
}
function step(state,u,v,frozen=false){
  const x=[u,v,Number(u!==0||v!==0),...Array(29).fill(0)];
  const hidden=affine('input_projection',x),rms=Math.sqrt(dot(hidden,hidden)/4+1e-6);
  const h=hidden.map(z=>z/rms),d=affine('blocks.0.drive',h),t=affine('blocks.0.time',h),g=affine('blocks.0.gate',h);
  const mix=d.map((y,i)=>{
    const q=flow(y,t[i]),a=frozen ? .5 : state.a[i];
    state.b[i]=q.B*state.b[i]+q.g*a+q.rb;
    state.a[i]=q.A*a+q.ra;
    state.mem[i]=Math.exp(-1)*state.mem[i]-Math.expm1(-1)*state.b[i];
    return 6*(state.b[i]-.375)/(1+Math.exp(-g[i]));
  });
  const delta=affine('blocks.0.out',mix);
  const features=[...hidden.map((x,i)=>x+delta[i]),...state.mem.map(x=>2*(x-.5)),0,0,1];
  const out=mv(W.readout,features);
  if(!out.every(Number.isFinite)||out[8]!==-out[9]||out[10]!==TAU)throw Error('readout');
  return out[9];
}
// Shared syntax gate. It never sees or stores either sign.
// Zeros are data. One extra terminal zero is inserted by run().
function syntax(events) {
  let phase=0,gap=0,tail=0,reason='valid';
  for(const [u,v] of events){
    if(phase===4)continue;
    if(u&&v){phase=4;reason='simultaneous';continue}
    if((u||v)&&Math.abs(u||v)<.5){phase=4;reason='small';continue}
    const role=u?1:v?2:0;
    if(role===0){
      if(phase===3){
        if(++tail>63){phase=4;reason='late_query'}
      }else if(phase)gap=Math.min(513,gap+1);
    }else if(!phase||role===phase){
      phase=role;gap=0;
    }else if(phase===3){phase=4;reason='interleaved'}
    else if(gap>512){phase=4;reason='long_gap'}
    else phase=3;
  }
  return reason;
}
function labelForScoring(events) {
  // Offline test oracle only. Derive the legal language by inspecting the last
  // nonzero index and the whole prefix, without the online gate's state machine.
  const pulses=[];
  for(const [i,[u,v]] of events.entries()){
    if(!u&&!v)continue;
    if((u&&v)||Math.max(Math.abs(u),Math.abs(v))<.5)return null;
    pulses.push({i,U:u!==0,value:Math.sign(u||v)});
  }
  if(!pulses.length||pulses.every(e=>e.U===pulses[0].U))return 0;
  const last=pulses.pop(),prior=pulses.at(-1);
  if(pulses.some(e=>e.U===last.U)||last.i-prior.i-1>512||events.length-last.i>64)return null;
  return last.value*prior.value;
}
function validate(row) {
  if(!row||Object.keys(row).sort().join()!=='events,group'||typeof row.group!=='string'||!row.group.length||
     !Array.isArray(row.events)||!row.events.every(e=>Array.isArray(e)&&e.length===2&&e.every(n=>Number.isFinite(n)&&Math.abs(n)<=1)))
    throw Error('expected {group: nonempty string, events: finite pairs in [-1,1]}');
}
function run(row){
  validate(row);
  const {group,events}=row;
  const A=fresh(),F=fresh(),z=[0,0],seen=[0,0],latch=[0,0],gate=[0,0,0,0];
  let stem,fixed_ready;
  for(let i=0;i<=events.length;i++){
    const [u,v]=i===events.length?[0,0]:events[i];
    stem=step(A,u,v);fixed_ready=step(F,u,v,true);
    const bits=[Math.sign(u),Math.sign(v)];
    for(let j=0;j<2;j++) {
      const local=bits[j],other=bits[1-j];
      if(local){
        z[j]=z[j]/4+3*local/4;seen[j]=1;latch[j]=local;
      }
      for(let k=0;k<2;k++){
        const h=2*j+k;
        if(local)gate[h]=gate[h]/4+3*local/4;
        else if(other)gate[h]*=.5+(1-2*k)*other/4;
      }
    }
  }
  const score={stem,fixed_ready,linear:seen[0]&&seen[1]?z[0]+z[1]-1:0,
    gated:2*((gate[0]-gate[1])+(gate[2]-gate[3])),bilinear:z[0]*z[1],slots:latch[0]*latch[1]};
  const reason=syntax(events),raw={},wrapped={};
  for(const key of names){
    raw[key]=decode(score[key]);wrapped[key]=reason==='valid'?raw[key]:0;
  }
  const oracle=labelForScoring(events);
  if((oracle===null)!==(reason!=='valid'))throw Error('admission disagreement');
  return {group,reason,events:events.length+1,score,raw,wrapped,target:oracle??0};
}
function report(rows,trace=false) {
  const totals={},groups=Object.create(null),classes=Object.create(null),records=[];
  for(const row of rows){
    const p=run(row);
    if(trace)records.push(p);
    const klass=p.reason!=='valid'?p.reason:p.target?'binary':'missing';
    for(const g of [totals,groups[p.group]||={},classes[klass]||={}]){
      g.n=(g.n||0)+1;g.events=(g.events||0)+p.events;
      g.prediction_counts||={};
      for(const key of names){
        const stat=g.prediction_counts[key]||={raw_correct:0,wrapped_correct:0,raw_zero:0,raw_wrong_nonzero:0};
        stat.raw_correct+=Number(p.raw[key]===p.target);
        stat.wrapped_correct+=Number(p.wrapped[key]===p.target);
        stat.raw_zero+=Number(p.raw[key]===0);
        stat.raw_wrong_nonzero+=Number(p.raw[key]!==0&&p.raw[key]!==p.target);
      }
      if(klass==='binary')g.min_signed_stem=Math.min(g.min_signed_stem??Infinity,p.target*p.score.stem);
      if(klass==='missing')g.max_abs_missing=Math.max(g.max_abs_missing??0,Math.abs(p.score.stem));
    }
  }
  if(!totals.n)throw Error('no episodes');
  return {totals,classes,groups,...(trace?{records}:{})};
}

function bounds(){
  // Lower and upper bounds on exp(-n/d) from rational sums for exp(+n/d).
  // Tail after degree 48 begins with term 49; following ratio <= n/(50d).
  const assertions=[];
  function test(condition,name) {
    if(!condition)throw Error('failed bound '+name);
    assertions.push(name);
  }
  function negexp(n,d,lo,hi,tag) {
    n=BigInt(n);d=BigInt(d);
    let S=1n,D=1n,t=1n;
    for(let i=1n;i<=48n;i++){t*=n;S=S*d*i+t;D*=d*i}
    const tailD=49n*d*(50n*d-n);
    const upper=S*tailD+t*n*50n*d;
    test(tailD>0n && D*tailD*BigInt(lo[1])>upper*BigInt(lo[0])
          && D*BigInt(hi[1])<S*BigInt(hi[0]),tag);
  }
  // Minimum active |d| at |pulse|=.5 is 1/sqrt(.312501).
  test(100n**2n*1000000n>178n**2n*312501n,'active drive');
  negexp(20,1,[0,1],[1,100000],'duration follows pulse presence');
  negexp(191,100,[0,1],[16,100],'high-hit branch');
  negexp(521,100,[0,1],[6,1000],'low-hit branch');
  negexp(165,100,[199*80,83000],[200*80,83000],'blank hit');
  negexp(144*999,100000,[0,1],[238,1000],'A+ upper');
  negexp(999,2000,[0,1],[607,1000],'A- upper');
  negexp(3,2,[223,1000],[1,1],'A+ lower');
  negexp(3,4,[472,1000],[1,1],'B lower');
  negexp(3*201,4*10000,[985,1000],[1,1],'blank B lower');
  negexp(201*7*512,10000*10,[74,100000],[1,1],'gap survival');
  negexp(3*201*64,4*10000,[38,100],[1,1],'tail survival');
  negexp(51*201*64,1000*10000,[100,107],[1,1],'tail ratio');
  // a+ <= .5/1.44 + (.238)(1-.5/1.44), a- >= .5/.512 + .607(1/3-.5/.512).
  test(50n*1000n+238n*(144n-50n)<503n*144n,'upper reset');
  test(500n*3000n+607n*(512n-1500n)>586n*512n*3n,'lower reset');
  // delta g >= (3/16)(.94*(.472-.238)/.75-.012).
  test(3n*(94n*234n-12n*75n)>52n*16n*75n,'g difference');
  // G_tail / B^tail < (3/16)*.2*.0201*64*1.07/.985 < .053.
  test(3n*2n*201n*64n*107n*1000n**2n<53n*16n*10n*10000n*100n*985n,'tail integral');
  test(38n*(52000n-384n*53n)>11n*100000n,'mixed gain');
  test(11n*8n*74n>6n*1000n,'margin');
  negexp(1,100,[0,1],[991,1000],'roundoff ready');
  negexp(15,1000,[0,1],[986,1000],'roundoff boundary');
  test(6300*2**-42<TAU&&6e-7-6300*2**-42>TAU,'conditional threshold');
  return {checks:assertions.length,certified_real_margin:6e-7,threshold:TAU,
    assumed_local_error:2**-42,conditional_readout_error_limit:6300*2**-42};
}

function developerRows() {
  const rows=[],zero=k=>Array.from({length:k},()=>[0,0]);
  const add=(group,events)=>rows.push({group,events});
  for(const [gap,wait] of [[0,0],[1,1],[8,15],[64,0],[512,0],[512,63]])
    for(const rev of [0,1])for(const swap of [0,1])
      for(const u of [.5,1])for(const v of [.5,1])for(const r of [1,-1])for(const s of [1,-1]){
        const pre=rev?[[r,0],[0,0],[-r,0],[-r,0],[-r,0]]:[];
        const events=[...pre,[r*u,0],...zero(gap),[0,v*s],...zero(wait)];
        add((swap?'VU':'UV')+(rev?'_revision':'_single'),swap?events.map(([a,b])=>[b,a]):events);
      }
  add('empty',[]);add('empty',zero(9));
  for(const r of [1,-1]){
    add('no_U',[[0,r],[0,-r]]);add('no_V',[[r,0],[0,0],[-r,0]]);
    add('no_U',[[0,r]]);add('no_V',[[r,0]]);
    for(const s of [1,-1]){
      add('simultaneous',[[r,s]]);
      add('simultaneous',[[r,0],[r,s],[0,s]]);
      add('too_small',[[.25*r,0],[0,s]]);
      add('interleave',[[r,0],[0,s],[-r,0]]);
      add('stale_no_reset',[[r,0],[0,s],[0,0],[r,0],[0,-s]]);
      for(const m of [513,2048])add('long_gap_'+m,[[r,0],...zero(m),[0,s]]);
      for(const k of [64,255])add('wait_'+k,[[r,0],[0,s],...zero(k)]);
    }
  }
  for(const [i,j,k] of [[1,-1,1],[-1,-1,1],[1,1,1],[1,-1,-1]])
    add('one_flip',[[i,0],[j,0],[0,k]]);
  return rows;
}
function grammarCheck(){
  const alphabet=[[0,0],[1,0],[-.5,0],[0,1],[0,-.5],[1,-1],[.25,0]];
  const counts={total:0,binary:0,missing:0,invalid:0};
  function visit(prefix){
    const y=labelForScoring(prefix),admitted=syntax(prefix)==='valid';
    if(admitted!==(y!==null))throw Error('grammar inconsistency');
    counts.total++;
    counts[y===null?'invalid':y?'binary':'missing']++;
    if(prefix.length<5)for(const e of alphabet)visit([...prefix,e]);
  }
  visit([]);
  return counts;
}
function dev() {
  const rows=developerRows(),out=report(rows,true);
  const unsupported=out.records.filter(x=>x.reason!=='valid'||x.group==='one_flip');
  const primary=out.records.filter(x=>/^(UV|VU)_/.test(x.group));
  const flips=out.records.filter(x=>x.group==='one_flip').map(x=>x.raw.stem);
  if(primary.length!==384||flips.join()!=='-1,-1,1,1')throw Error('development coverage');
  for(const p of primary) {
    if(p.target*p.score.stem<6e-7||p.raw.fixed_ready!==0)throw Error('binary development failure');
    for(const n of ['gated','bilinear','slots'])if(p.raw[n]!==p.target)throw Error(n);
  }
  if(out.classes.missing.prediction_counts.stem.raw_zero!==out.classes.missing.n||
     out.totals.prediction_counts.stem.wrapped_correct!==out.totals.n)throw Error('rejection failure');
  const passingLinear=primary.filter(r=>r.raw.linear===r.target).length;
  if(passingLinear!==288)throw Error('additive bound');
  const short={};
  for(const [group,item] of Object.entries(out.groups)){
    short[group]=[item.n,item.events,item.prediction_counts.stem.raw_correct,item.prediction_counts.stem.wrapped_correct];
  }
  const witnesses=unsupported.map((r,i)=>[r.group,r.target,r.raw.stem,r.wrapped.stem,r.score.stem]);
  return {development_only:true,weight_sha256:weightHash,bounds:bounds(),grammar_only:grammarCheck(),totals:out.totals,
    primary:{n:primary.length,linear_correct:passingLinear,stem_min_signed:Math.min(...primary.map(p=>p.target*p.score.stem))},
    missing_abs_max:out.classes.missing.max_abs_missing,groups_n_events_raw_wrapped:short,
    witnesses_group_target_raw_wrapped_margin:witnesses};
}


module.exports={run,report,developerRows,bounds,dev};
if(require.main===module){
  const a=process.argv.slice(2);
  if(a.length===1&&a[0]==='--dev')console.log(JSON.stringify(dev(),null,2));
  else if(a.join(' ')==='--dev --emit'){
    for(const row of developerRows())console.log(JSON.stringify(row));
  }else if(a[0]==='--file'&&(a.length===2||a.length===3&&a[2]==='--trace')){
    const raw=fs.readFileSync(a[1]);
    const rows=raw.toString('utf8').split(/\r?\n/).filter(s=>s.trim()).map(line=>JSON.parse(line));
    console.log(JSON.stringify({weight_sha256:weightHash,input_sha256:hash(raw),...report(rows,a.length===3)},null,2));
  }else throw Error('usage: node evidence_bind.cjs --dev [--emit] | --file panel.jsonl [--trace]');
}
