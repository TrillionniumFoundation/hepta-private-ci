"use strict";
// Saved-data diagnostic only. No filesystem, network, model, fit, exp, log, RNG, H or Owner.
// Inputs: the three exact, bounded JSON objects in SOURCE_BINDINGS.json; no test/UJI argument.
const rational = (()=>{
const D=1n<<160n;
const abs=x=>x<0n?-x:x;
function gcd(a,b){a=abs(a);b=abs(b);while(b){const r=a%b;a=b;b=r;}return a;}
function f(n,d=1n){n=BigInt(n);d=BigInt(d);if(!d)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return {n:n/g,d:d/g};}
const add=(a,b)=>f(a.n*b.d+b.n*a.d,a.d*b.d),neg=a=>({n:-a.n,d:a.d});
const sub=(a,b)=>add(a,neg(b)),mul=(a,b)=>f(a.n*b.n,a.d*b.d),div=(a,b)=>f(a.n*b.d,a.d*b.n);
const cmp=(a,b)=>{const x=a.n*b.d-b.n*a.d;return x<0n?-1:x>0n?1:0;};
const fromObject=x=>f(x.numerator,x.denominator),obj=x=>({numerator:x.n.toString(),denominator:x.d.toString()});
const approx=x=>Number(x.n)/Number(x.d);
function word(s){if(!/^[0-9a-f]{16}$/.test(s))throw Error("word");const a=new Uint8Array(8);for(let i=0;i<8;i++)a[i]=parseInt(s.slice(2*i,2*i+2),16);const v=new DataView(a.buffer).getFloat64(0,true);if(!Number.isFinite(v))throw Error("nonfinite");return v;}
function wordf(s){let b=0n;for(let i=7;i>=0;i--)b=(b<<8n)|BigInt("0x"+s.slice(2*i,2*i+2));const sign=(b>>63n)?-1n:1n,e=Number((b>>52n)&2047n),fr=b&((1n<<52n)-1n);if(e===2047)throw Error("nonfinite");const m=e?((1n<<52n)|fr):fr,shift=(e?e-1023:-1022)-52;return shift>=0?f(sign*m*(1n<<BigInt(shift))):f(sign*m,1n<<BigInt(-shift));}
function linearInterval(c,atoms){let lo=f(0),hi=f(0);for(let k=0;k<3;k++){const v=c[k],a=atoms[k];lo=add(lo,mul(v,v.n<0n?a[1]:a[0]));hi=add(hi,mul(v,v.n<0n?a[0]:a[1]));}return [lo,hi];}
return {D,f,add,sub,mul,div,neg,cmp,fromObject,obj,approx,word,wordf,linearInterval};
})();
const sha256 = function(bytes){const K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];const H=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19],n=bytes.length,pad=new Uint8Array(Math.ceil((n+9)/64)*64);pad.set(bytes);pad[n]=128;const v=new DataView(pad.buffer);v.setUint32(pad.length-8,Math.floor(n/0x20000000));v.setUint32(pad.length-4,(n*8)>>>0);const ro=(x,k)=>(x>>>k)|(x<<(32-k)),w=new Uint32Array(64);for(let off=0;off<pad.length;off+=64){for(let i=0;i<16;i++)w[i]=v.getUint32(off+4*i);for(let i=16;i<64;i++){const a=w[i-15],b=w[i-2];w[i]=(w[i-16]+(ro(a,7)^ro(a,18)^(a>>>3))+w[i-7]+(ro(b,17)^ro(b,19)^(b>>>10)))>>>0;}let[a,b,c,d,e,f,g,h]=H;for(let i=0;i<64;i++){const t1=(h+(ro(e,6)^ro(e,11)^ro(e,25))+((e&f)^(~e&g))+K[i]+w[i])>>>0,t2=((ro(a,2)^ro(a,13)^ro(a,22))+((a&b)^(a&c)^(b&c)))>>>0;h=g;g=f;f=e;e=(d+t1)>>>0;d=c;c=b;b=a;a=(t1+t2)>>>0;}[a,b,c,d,e,f,g,h].forEach((x,i)=>H[i]=(H[i]+x)>>>0);}return H.map(x=>x.toString(16).padStart(8,"0")).join("");};
function analyze_saved_predictions(fit,cal,projection,atoms,q,sha256){
const need=(x,s)=>{if(!x)throw Error(s);},eq=(a,b)=>q.cmp(a,b)===0,Z=q.f(0),O=q.f(1);
need(fit.work.suffix_predictions.length===256 && cal.work.predictions.length===128,"fixed prediction counts");
need(projection.B.length===256&&projection.cal.length===128,"allowed projection counts");
const tw=fit.fit.target_words;
need(JSON.stringify(tw)===JSON.stringify(["000000000000f03f","25f494c08503b53f","76530de03f997b3f"]),"original TARGET_WORDS");
const a=q.wordf(tw[1]),b=q.wordf(tw[2]),den=q.add(q.sub(O,q.mul(q.f(2),a)),b);
need(q.cmp(den,Z)>0,"positive moment denominator");
const heads={B:new Map(),cal:new Map()},headstats={B:{},cal:{}};
let argmax_checks=0,head_class_joins=0;
for(const [phase,records,n] of [["B",fit.work.head_records,256],["cal",cal.work.head_records,128]]){
 need(records.length===n*4,"four fixed saved heads");
 for(const r of records){
  need(Number.isInteger(r.pair)&&r.pair>=0&&r.pair<n&&[0,1].includes(r.side)&&[4,6].includes(r.stop),"head key");
  need(r.score_words.length===10,"ten saved head scores");
  const scores=r.score_words.map(q.word);let best=0;
  for(let k=1;k<10;k++)if(scores[k]>scores[best])best=k;
  need(best===r.selected,"saved argmax");argmax_checks++;
  const key=[r.pair,r.side,r.stop].join(":");need(!heads[phase].has(key),"unique head");
  heads[phase].set(key,r.selected);
  const lab=projection[phase][r.pair].labels[r.side],wrong=best!==lab;
  const sorted=scores.slice().sort((x,y)=>y-x),gap=sorted[0]-sorted[1],gkey=r.side+":"+r.stop;
  const v=headstats[phase][gkey]||(headstats[phase][gkey]={count:0,errors:0,correct_gap_sum:0,wrong_gap_sum:0,correct_max_sum:0,wrong_max_sum:0});
  v.count++;v.errors+=+wrong;v[wrong?"wrong_gap_sum":"correct_gap_sum"]+=gap;v[wrong?"wrong_max_sum":"correct_max_sum"]+=sorted[0];
 }
}
const classesB=fit.fit.classes,classesCal=projection.cal.map((r,i)=>[
 [r.old_stop8_classes[0],heads.cal.get(i+":1:4")],
 [heads.cal.get(i+":0:6"),heads.cal.get(i+":1:6")],
 [heads.cal.get(i+":0:4"),r.old_stop8_classes[1]]]);
need(classesB.length===256,"B classes");
for(let i=0;i<256;i++){
 need(eq(q.f(projection.B[i].global_pair),q.f(256+i)),"B global index");
 for(const [arm,side,stop] of [[0,1,4],[1,0,6],[1,1,6],[2,0,4]]){
  need(classesB[i][arm][side]===heads.B.get(i+":"+side+":"+stop),"B class/head join");head_class_joins++;
 }
}
for(let i=0;i<128;i++)need(projection.cal[i].global_pair===512+i,"cal global index");
const errorsB=classesB.map((row,i)=>row.map(pair=>pair.map((c,j)=>+(c!==projection.B[i].labels[j]))));
const errorsCal=classesCal.map((row,i)=>row.map(pair=>pair.map((c,j)=>+(c!==projection.cal[i].labels[j]))));
const target=errs=>[q.wordf(tw[2-errs[0]-errs[1]]),q.f(errs[0]),q.f(errs[1])];
const groups={},metrics={};let clip_route_checks=0;
function simplex(words){
 const [m,r0,r1]=words.map(q.wordf),sum=q.add(r0,r1);
 const p11=q.div(q.sub(q.sub(m,b),q.mul(q.sub(a,b),sum)),den);
 const ps=[q.add(q.sub(O,sum),p11),q.sub(r0,p11),q.sub(r1,p11),p11];
 need(eq(ps.reduce(q.add,Z),O),"simplex algebra sum");
 return {ps,bad:ps.map(x=>q.cmp(x,Z)<0),range:q.cmp(r0,Z)>=0&&q.cmp(r1,Z)>=0&&q.cmp(r0,O)<=0&&q.cmp(r1,O)<=0};
}
function addmetrics(key,words,targets){
 let z=metrics[key];
 if(!z)z=metrics[key]=Array.from({length:words.length},()=>({n:0,sum:Z,abs:Z,sq:Z,max:Z}));
 for(let k=0;k<words.length;k++){
  const d=q.sub(q.wordf(words[k]),targets[k]),ad=d.n<0n?q.neg(d):d;
  z[k].n++;z[k].sum=q.add(z[k].sum,d);z[k].abs=q.add(z[k].abs,ad);z[k].sq=q.add(z[k].sq,q.mul(d,d));if(q.cmp(ad,z[k].max)>0)z[k].max=ad;
 }
}
function record(phase,index,pred,targets,isRoot=false){
 need(pred.complete===true&&[44,64,46].includes(pred.stage),"complete fixed prediction");
 const clipped=pred.raw_words.map((s,k)=>{const v=q.word(s);return Math.min(1,Math.max(k%3===0?q.word(tw[2]):0,v));});
 need(pred.clipped_words.length===6&&pred.raw_words.length===6,"six predictions");
 for(let k=0;k<6;k++)need(Object.is(clipped[k],q.word(pred.clipped_words[k]))||clipped[k]===q.word(pred.clipped_words[k]),"saved clip");
 const side=clipped[1]<=clipped[4]&&clipped[2]<=clipped[5]&&clipped[0]<clipped[3]?0:1;
 need(side===pred.side,"saved decision");clip_route_checks++;
 const key=phase+"_"+pred.stage,g=groups[key]||(groups[key]={nodes:0,selected_side:[0,0],raw:{actions:0,invalid:0,selected_invalid:0,negative_cells:[0,0,0,0],risk_range_invalid:0,worst_negative:Z,first_witness:null,invalid_pairs:[]},clipped:{actions:0,invalid:0,selected_invalid:0,negative_cells:[0,0,0,0],risk_range_invalid:0,worst_negative:Z,first_witness:null,invalid_pairs:[]}});
 g.nodes++;g.selected_side[side]++;
 for(const kind of ["raw","clipped"]){
  const stat=g[kind],words=pred[kind+"_words"];let nodebad=false;
  for(let action=0;action<2;action++){
   const w=words.slice(3*action,3*action+3),r=simplex(w),bad=r.bad.some(Boolean);
   stat.actions++;stat.invalid+=+bad;stat.risk_range_invalid+=+!r.range;
   if(action===side)stat.selected_invalid+=+bad;
   for(let k=0;k<4;k++){stat.negative_cells[k]+=+r.bad[k];if(q.cmp(r.ps[k],stat.worst_negative)<0)stat.worst_negative=r.ps[k];}
   if(bad){nodebad=true;if(!stat.first_witness)stat.first_witness={local_pair:index,global_pair:(phase==="B"?256:512)+index,action,selected:action===side,words:w,p00_p10_p01_p11:r.ps.map(q.obj)};}
  }
  if(nodebad)stat.invalid_pairs.push(index);
  if(targets){
   if(isRoot)addmetrics(key+"_selected_"+kind,words.slice(3*side,3*side+3),targets);
   else addmetrics(key+"_both_actions_"+kind,words,targets);
  }
 }
}
for(let i=0;i<256;i++){
 const r=fit.work.suffix_predictions[i];need(r.pair===i,"B order");
 need(r.at64.side===fit.fit.suffix64_choices[i]&&r.at46.side===fit.fit.suffix46_choices[i],"B suffix identities");
 record("B",i,r.at64,target(errorsB[i][0]).concat(target(errorsB[i][1])));
 record("B",i,r.at46,target(errorsB[i][1]).concat(target(errorsB[i][2])));
}
const paths={},candidate=cal.calibration.candidate_arms;
for(let i=0;i<128;i++){
 const r=cal.work.predictions[i];need(r.decisions.length===2&&r.arm===candidate[i],"two saved decisions");
 const [root,tail]=r.decisions;need(root.stage===44&&tail.stage===(root.side===0?64:46),"reachable stage");
 const arm=tail.stage===64?tail.side:tail.side+1;need(arm===r.arm,"reachable terminal arm");
 record("cal",i,root,target(errorsCal[i][arm]),true);
 record("cal",i,tail,target(errorsCal[i][tail.stage===64?0:1]).concat(target(errorsCal[i][tail.stage===64?1:2])));
 const pk="44:"+root.side+"->"+tail.stage+":"+tail.side;
 (paths[pk]||(paths[pk]={pairs:[],candidate_errors:[0,0],baseline_errors:[0,0],fix:[0,0],harm:[0,0]})).pairs.push(i);
 const pp=paths[pk];for(let j=0;j<2;j++){const old=errorsCal[i][2][j],v=errorsCal[i][arm][j];pp.candidate_errors[j]+=v;pp.baseline_errors[j]+=old;pp.fix[j]+=+(old===1&&v===0);pp.harm[j]+=+(old===0&&v===1);}
}
for(const g of Object.values(groups))for(const k of ["raw","clipped"]){g[k].worst_negative_decimal=q.approx(g[k].worst_negative);g[k].worst_negative=q.obj(g[k].worst_negative);}
for(const [k,slots] of Object.entries(metrics))metrics[k]=slots.map(s=>({n:s.n,bias:q.obj(q.div(s.sum,q.f(s.n))),mae:q.obj(q.div(s.abs,q.f(s.n))),mse:q.obj(q.div(s.sq,q.f(s.n))),max_abs:q.obj(s.max),bias_decimal:q.approx(q.div(s.sum,q.f(s.n))),mae_decimal:q.approx(q.div(s.abs,q.f(s.n))),mse_decimal:q.approx(q.div(s.sq,q.f(s.n))),max_abs_decimal:q.approx(s.max)}));
function outcomes(errs,arms){
 const out={n:errs.length,errors:[0,0],correct_count_hist:[0,0,0],cells_p00_p10_p01_p11:[0,0,0,0]};
 for(let i=0;i<errs.length;i++){const e=errs[i][arms[i]];out.errors[0]+=e[0];out.errors[1]+=e[1];out.correct_count_hist[2-e[0]-e[1]]++;out.cells_p00_p10_p01_p11[e[0]+2*e[1]]++;}
 return out;
}
function gate(arms,saved){
 const n=128,base=Array(n).fill(2),old=outcomes(errorsCal,base),fresh=outcomes(errorsCal,arms),hist=fresh.correct_count_hist.map((x,k)=>x-old.correct_count_hist[k]);
 const vertices=[],risk=[[],[]],fix=[[],[]],harm=[[],[]];let allExact=true;
 for(let i=0;i<n;i++){
  const ec=errorsCal[i][arms[i]],eb=errorsCal[i][2],kc=2-ec[0]-ec[1],kb=2-eb[0]-eb[1];
  const coeff=hist.map((d,k)=>q.f(511*d+n*(+(kc===k)-+(kb===k)),512*n));
  const iv=q.linearInterval(coeff,atoms);vertices.push(iv.map(q.obj));
  if(saved)for(let e=0;e<2;e++)need(eq(iv[e],q.fromObject(saved.moment_vertices[i][e])),"full signed vertex exact");
  for(let j=0;j<2;j++){
   const delta=fresh.errors[j]-old.errors[j],v=q.f(511*delta+n*(ec[j]-eb[j]),512*n);risk[j].push(v);
   if(eb[j]===1&&ec[j]===0)fix[j].push(i);if(eb[j]===0&&ec[j]===1)harm[j].push(i);
  }
 }
 const min=(xs)=>xs.reduce((x,y)=>q.cmp(x,y)<=0?x:y),max=(xs)=>xs.reduce((x,y)=>q.cmp(x,y)>=0?x:y);
 const lows=vertices.map(v=>q.fromObject(v[0])),his=vertices.map(v=>q.fromObject(v[1])),support=risk.map(max);
 if(saved){for(let j=0;j<2;j++)need(eq(support[j],q.fromObject(saved.per_output_error_support[j])),"exact risk support");need(eq(max(his),q.fromObject(saved.worst_moment_delta_upper)),"exact worst upper");need(eq(max(lows),q.fromObject(saved.worst_moment_delta_lower)),"exact worst lower");}
 return {baseline:old,candidate:fresh,hist_delta:hist,uniform_moment_delta:q.linearInterval(hist.map(x=>q.f(x,n)),atoms).map(q.obj),vertices,all_128_endpoint_matches:!!saved,strict_positive_lower_vertices:lows.filter(x=>q.cmp(x,Z)>0).length,min_lower:q.obj(min(lows)),max_lower:q.obj(max(lows)),max_upper:q.obj(max(his)),max_upper_decimal:q.approx(max(his)),error_support:support.map(q.obj),error_delta:fresh.errors.map((x,j)=>x-old.errors[j]),fix_rows:fix,harm_rows:harm};
}
const gates={candidate:gate(candidate,cal.calibration.candidate_vs_anchor48)};
for(const s of cal.work.static_gates)gates["static"+s.arm]=gate(Array(128).fill(s.arm),s.gate);
gates.static2=gate(Array(128).fill(2),null);
const B_outcomes={};for(let arm=0;arm<3;arm++)B_outcomes["static"+arm]=outcomes(errorsB,Array(256).fill(arm));
B_outcomes.suffix64=outcomes(errorsB,fit.fit.suffix64_choices);
B_outcomes.suffix46=outcomes(errorsB,fit.fit.suffix46_choices.map(x=>x+1));

function f64bytes(numbers){
 const raw=new Uint8Array(numbers.length*8),v=new DataView(raw.buffer);
 numbers.forEach((x,i)=>{need(Number.isFinite(x),"finite target word");v.setFloat64(8*i,x,true);});return raw;
}
const numbers=tw.map(q.word),terminalNumbers=errorsB.map(row=>row.map(e=>[numbers[2-e[0]-e[1]],e[0],e[1]]));
need(sha256(new Uint8Array(projection.B.flatMap(x=>x.labels)))===fit.fit.labels_payload.sha256,"B original labels payload");
need(sha256(f64bytes(terminalNumbers.flat(2)))===fit.fit.terminal_targets.sha256,"complete original terminal targets");
const targetJoins=[];
for(const s of [64,46,44]){
 const rows=terminalNumbers.map((r,i)=>s===64?r[0].concat(r[1]):s===46?r[1].concat(r[2]):
  r[fit.fit.suffix64_choices[i]].concat(r[1+fit.fit.suffix46_choices[i]]));
 const got=sha256(f64bytes(rows.flat())),saved=fit.work.fits.find(x=>x.stage===s).targets.sha256;
 need(got===saved,"same actual stage target:"+s);targetJoins.push({stage:s,sha256:got,bytes:rows.length*6*8,passed:true});
}
const risk_gate_errors={};
for(const [phase,rows,errors]of [["B",fit.work.suffix_predictions.flatMap((r,i)=>[[i,r.at64],[i,r.at46]]),errorsB],
 ["cal",cal.work.predictions.map((r,i)=>[i,r.decisions[1]]),errorsCal]]){
 for(const [i,p]of rows){
  const k=phase+"_"+p.stage,s=risk_gate_errors[k]||(risk_gate_errors[k]={selected_left:0,true_risk_increases:[0,0],either_true_risk_increase:0,true_moment_worse:0,true_moment_equal:0,true_moment_better:0,predicted_delta_sum:[Z,Z,Z],actual_delta_sum:[Z,Z,Z],harm_rows:[]});
  if(p.side!==0)continue;
  const lo=p.stage===64?0:1,hi=lo+1,w=p.clipped_words.map(q.wordf),tl=target(errors[i][lo]),tr=target(errors[i][hi]);
  s.selected_left++;
  const pd=w.slice(0,3).map((v,j)=>q.sub(v,w[j+3])),ad=tl.map((v,j)=>q.sub(v,tr[j]));
  for(let j=0;j<3;j++){s.predicted_delta_sum[j]=q.add(s.predicted_delta_sum[j],pd[j]);s.actual_delta_sum[j]=q.add(s.actual_delta_sum[j],ad[j]);}
  const harm=[errors[i][lo][0]>errors[i][hi][0],errors[i][lo][1]>errors[i][hi][1]];
  for(let j=0;j<2;j++)s.true_risk_increases[j]+=+harm[j];s.either_true_risk_increase+=+harm.some(Boolean);
  const sign=q.cmp(tl[0],tr[0]);s[sign>0?"true_moment_worse":sign<0?"true_moment_better":"true_moment_equal"]++;
  if(harm.some(Boolean))s.harm_rows.push({local_pair:i,global_pair:i+(phase==="B"?256:512),predicted_delta:pd.map(q.obj),actual_errors:[errors[i][lo],errors[i][hi]]});
 }
}
for(const s of Object.values(risk_gate_errors))for(const k of ["predicted_delta_sum","actual_delta_sum"]){s[k+"_decimal"]=s[k].map(q.approx);s[k]=s[k].map(q.obj);}
const path_moment_coefficients={};
for(const [k,v]of Object.entries(paths)){
 const coeff=[0,0,0];for(const i of v.pairs){coeff[2-errorsCal[i][candidate[i]][0]-errorsCal[i][candidate[i]][1]]++;coeff[2-errorsCal[i][2][0]-errorsCal[i][2][1]]--;}
 path_moment_coefficients[k]={n:v.pairs.length,unnormalized_atom_coefficients:coeff,uniform_root_contribution:q.linearInterval(coeff.map(c=>q.f(c,128)),atoms).map(q.obj)};
}

return {targetJoins,risk_gate_errors,path_moment_coefficients,schema:"hepta.pen-dynamic.saved-diagnostic.v1",scope:{B_global_pairs:[256,512],cal_global_pairs:[512,640],new_fit_calls:0,new_model_calls:0,new_exp_log_calls:0,new_H_Owner_calls:0,UJI_or_test_reads:0,missing_saved_predictions:["root44 on all B","unvisited CAL suffix"]},target_words:tw,moment_denominator:q.obj(den),argmax_checks,head_class_joins,clip_route_checks,groups,metrics,headstats,paths,gates,B_outcomes};
}
function diagnose(fit,cal,allowedProjection){
 const D=1n<<160n;
 const atoms=[[rational.f(1),rational.f(1)],[rational.f(119967359889133002047987415323700652923298582896n,D),rational.f(119967359889133002047987415323700652923298587032n,D)],[rational.f(9847520571412253989342363964672451682879684652n,D),rational.f(9847520571412253989342363964672451682879684995n,D)]];
 return analyze_saved_predictions(fit,cal,allowedProjection,atoms,rational,sha256);
}
