function scoreDynamicCalibration(input) {
  const abs=x=>x<0n?-x:x;
  const gcd=(a,b)=>{a=abs(a);b=abs(b);while(b){const t=a%b;a=b;b=t;}return a;};
  const Q=(n,d=1n)=>{n=BigInt(n);d=BigInt(d);if(!d)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return{n:n/g,d:d/g};};
  const read=x=>Q(x.numerator,x.denominator),out=x=>({numerator:String(x.n),denominator:String(x.d)});
  const add=(a,b)=>Q(a.n*b.d+b.n*a.d,a.d*b.d),mul=(a,b)=>Q(a.n*b.n,a.d*b.d);
  const cmp=(a,b)=>a.n*b.d<b.n*a.d?-1:a.n*b.d>b.n*a.d?1:0;
  const equal=(a,b)=>cmp(a,b)===0, same=(a,b)=>equal(a[0],b[0])&&equal(a[1],b[1]);
  const N=128, C=input.comparison;
  if(C.contexts!==N||C.epsilon.numerator!=="1"||C.epsilon.denominator!=="512"||input.rows.length!==N||input.arms.length!==N||input.heads.length!==512)throw Error("fixed comparison identity");
  const atoms=[[Q(1),Q(1)]];
  for(const arg of [[-5,2],[-5,1]]){const a=input.atoms.find(x=>JSON.stringify(x.argument)===JSON.stringify(arg));if(!a||a.interval.denominator_power!==160)throw Error("atom");atoms.push([Q(a.interval.lo,1n<<160n),Q(a.interval.hi,1n<<160n)]);}
  const interval=coeff=>{let low=Q(0),high=Q(0);for(let i=0;i<3;i++){const x=coeff[i];low=add(low,mul(x,atoms[i][x.n<0n?1:0]));high=add(high,mul(x,atoms[i][x.n<0n?0:1]));}return[low,high];};
  const heads=new Map();let scoreWordCount=0;
  for(const r of input.heads){
    if(!Number.isInteger(r.pair)||r.pair<0||r.pair>=N||![0,1].includes(r.side)||![4,6].includes(r.stop)||r.score_words.length!==10)throw Error("head shape");
    const key=r.pair+":"+r.side+":"+r.stop;if(heads.has(key))throw Error("duplicate head");
    const values=r.score_words.map(s=>{if(!/^[0-9a-f]{16}$/.test(s))throw Error("score word");const b=new Uint8Array(8);for(let j=0;j<8;j++)b[j]=parseInt(s.slice(j*2,j*2+2),16);const v=new DataView(b.buffer).getFloat64(0,true);if(!Number.isFinite(v))throw Error("nonfinite score");scoreWordCount++;return v;});
    let best=0;for(let j=1;j<10;j++)if(values[j]>values[best])best=j;
    if(best!==r.selected)throw Error("saved argmax");heads.set(key,best);
  }
  const stops=[[8,4],[6,6],[4,8]], bh=[0,0,0],ch=[0,0,0], be=[0,0],ce=[0,0],fix=[0,0],harm=[0,0],deltas=[],rows=[],transitions={};
  for(let i=0;i<N;i++){
    const row=input.rows[i],arm=input.arms[i];if(row.global_pair!==512+i||!Number.isInteger(arm)||arm<0||arm>2||row.labels.length!==2||row.old_stop8_classes.length!==2)throw Error("row identity");
    const prediction=(side,stop)=>stop===8?row.old_stop8_classes[side]:heads.get(i+":"+side+":"+stop);
    const baseline=stops[2].map((s,j)=>prediction(j,s)),candidate=stops[arm].map((s,j)=>prediction(j,s));
    const eb=baseline.map((v,j)=>Number(v!==row.labels[j])),ec=candidate.map((v,j)=>Number(v!==row.labels[j]));
    const kb=2-eb[0]-eb[1],kc=2-ec[0]-ec[1],delta=[0,0,0];delta[kb]--;delta[kc]++;
    bh[kb]++;ch[kc]++;for(let j=0;j<2;j++){be[j]+=eb[j];ce[j]+=ec[j];fix[j]+=Number(eb[j]===1&&ec[j]===0);harm[j]+=Number(eb[j]===0&&ec[j]===1);}
    const transition=kb+"->"+kc;transitions[transition]=(transitions[transition]||0)+1;deltas.push(delta);
    rows.push({global_pair:row.global_pair,arm,labels:row.labels,baseline,candidate,baseline_errors:eb,candidate_errors:ec,terminal_coefficient_delta:delta});
  }
  const difference=ch.map((x,i)=>x-bh[i]), bm=interval(bh.map(x=>Q(x,N))),cm=interval(ch.map(x=>Q(x,N)));
  if(!same(bm,C.baseline_moment.map(read))||!same(cm,C.candidate_moment.map(read)))throw Error("uniform joint moments");
  const vertices=deltas.map((delta,k)=>{const v=interval(delta.map((x,i)=>Q(511*difference[i]+N*x,512*N)));if(!same(v,C.moment_vertices[k].map(read)))throw Error("common-root vertex "+k);return v;});
  const maxLo=vertices.map(v=>v[0]).reduce((a,b)=>cmp(a,b)>0?a:b),maxHi=vertices.map(v=>v[1]).reduce((a,b)=>cmp(a,b)>0?a:b);
  if(!equal(maxLo,read(C.worst_moment_delta_lower))||!equal(maxHi,read(C.worst_moment_delta_upper)))throw Error("worst interval");
  const risk=[0,1].map(j=>{const d=rows.map(r=>r.candidate_errors[j]-r.baseline_errors[j]);const sum=d.reduce((a,b)=>a+b,0),mx=Math.max(...d),v=Q(511*sum+N*mx,512*N);if(!equal(v,read(C.per_output_error_support[j])))throw Error("error support");return{output:j,baseline_errors:be[j],candidate_errors:ce[j],fixed:fix[j],harmed:harm[j],net_error_change:sum,maximum_pointwise_error_change:mx,worst_same_root_support:out(v)};});
  return{schema:"hepta.root.pen-dynamic.independent-calibration-score.v1",method:"Rescore original selected routes against scoped saved calibration labels and head words; exact BigInt interval algebra with the same root mixture. No candidate fit, model forward, exponential or logarithm evaluation.",contexts:N,saved_F64_score_words_checked:scoreWordCount,saved_new_head_argmax_checks:heads.size,baseline_histogram_by_number_correct:bh,candidate_histogram_by_number_correct:ch,histogram_difference:difference,transition_counts_by_number_correct:transitions,per_output:risk,baseline_moment:bm.map(out),candidate_moment:cm.map(out),same_root_vertices_verified:N,worst_moment_delta_lower:out(maxLo),worst_moment_delta_upper:out(maxHi),uniform_moment_increase_strict:cmp(cm[0],bm[1])>0,all_same_root_vertex_lower_positive:vertices.every(v=>v[0].n>0n),calibration_quality_accepted:false,rows,limitations:["Only the already exposed 128-pair calibration population is rescored.","The selected route and saved readout scores are consumed as actual records; controller weights are not newly evaluated.","Legacy test label fields and UJI are not used.","Fixed-policy terminal moment linearity in the root law does not establish vertex sufficiency for general recursive NDU."]};
}
