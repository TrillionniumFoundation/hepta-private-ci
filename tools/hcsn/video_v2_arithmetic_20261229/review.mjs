// Run with Node on the pinned public QUALIFICATION.json file.
import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";

function review(doc) {
  const check=(v,name)=>{if(!v)throw Error(name)};
  const indices=n=>Array.from({length:n},(_,i)=>i);
  const sum=a=>a.reduce((n,x)=>n+x,0),mean=a=>sum(a)/a.length;
  let maxResidual=0,numbers=0,arms=0;
  const match=(a,b)=>{
    let r=Math.abs(a-b);
    check(r<=1e-14,'metric residual');
    maxResidual=Math.max(maxResidual,r);
  };
  function validate(t,n){
    check(t.captures===n && t.windows===17*n && t.window_horizon_mse.length===t.windows,'dimensions');
    const rows=t.window_horizon_mse,names=Object.keys(t.capture_mse);
    check(names.length===n && rows.every(a=>a.length===4 && a.every(x=>Number.isFinite(x)&&x>=0&&x<=1)),'matrix');
    const m=rows.map(mean);
    match(t.mse,mean(m));
    for(let h=0;h<4;h++) match(t.per_horizon_mse[h],mean(rows.map(x=>x[h])));
    // Recover the capture corresponding to each 17-row block by its complete 4-horizon fingerprint.
    const matched=new Set();
    for(let j=0;j<n;j++){
      const group=rows.slice(j*17,j*17+17);
      const h=indices(4).map(i=>mean(group.map(a=>a[i])));
      const key=names.filter(name=>h.every((v,i)=>Math.abs(v-t.per_capture_horizon_mse[name][i])<1e-14));
      check(key.length===1 && !matched.has(key[0]),'correspondence');
      matched.add(key[0]);
      h.forEach((v,i)=>match(v,t.per_capture_horizon_mse[key[0]][i]));
      match(mean(h),t.capture_mse[key[0]]);
    }
    numbers+=4*rows.length;
    arms++;
  }
  check(doc.passed && doc.identical_training_batches_between_arms && !doc.global_ndu_improvement_claim,'scope');
  const checkpoints={},cpu={};
  for(const run of doc.training){
    let k=run.kind+'_'+run.seed;
    let models=run.checkpoints;
    check(run.steps_completed===400 && models.map(x=>x.step).join(',')==='0,50,100,200,400','steps');
    for(const a of models)validate(a.validation,7);
    let winner=models.slice().sort((a,b)=>a.validation.mse-b.validation.mse || a.step-b.step)[0];
    check(winner.step>0 && winner.step===run.selected_checkpoint.step &&
          winner.state_dict_digest===run.selected_state_dict_digest &&
          Object.values(run.qualification.gates).every(x=>x===true),'selection');
    checkpoints[k]=winner.step;
    cpu[k]=run.actual_gradient_update_seconds;
  }
  for(let seed of [2993,2995]){
    let h=doc.training.filter(t=>t.seed===seed);
    check(h.length===2 && h[0].batch_sequence_sha256===h[1].batch_sequence_sha256,'paired mini-batches');
  }
  const t=doc.test;
  for(const a of Object.values(t))validate(a,6);
  let names=Object.keys(t.copy_last.capture_mse);
  function vector(method){
    let pair=method in t?[t[method]]:[t[method+'_2993'],t[method+'_2995']];
    return names.map(n=>indices(4).map(i=>mean(pair.map(m=>m.per_capture_horizon_mse[n][i]))));
  }
  function assess(a,b){
    let v=vector(a),w=vector(b),d=v.map((row,i)=>row.map((x,h)=>x-w[i][h])),rows=d.map(mean);
    let minus=indices(6).map(i=>mean(rows.filter((_,j)=>j!==i)));
    let permute=indices(64).map(m=>mean(rows.map((x,i)=>((m>>i)&1)?x:-x)));
    let u=mean(rows);
    return {gap:u,relative_percent:100*u/mean(w.map(mean)),wins:rows.filter(x=>x<0).length,
      captures:Object.fromEntries(names.map((k,i)=>[k,rows[i]])),
      horizon:indices(4).map(h=>mean(d.map(z=>z[h]))),
      leave_one_out:[Math.min(...minus),Math.max(...minus)],
      sign_flip_abs_ge:permute.filter(x=>Math.abs(x)>=Math.abs(u)-1e-15).length,
      sign_flip_total:64};
  }
  return {arithmetic_only:true,used_gpu:false,trained_here:false,prior_training:'upstream AdamW',
      checkpoints,reported_update_seconds:cpu,arms,numbers,maxResidual,
      hcsn_minus_copy:assess('hcsn','copy_last'),hcsn_minus_mlp:assess('hcsn','mlp'),
      mlp_minus_copy:assess('mlp','copy_last')};
}

const bytes=readFileSync(process.argv[2]);
if(createHash("sha256").update(bytes).digest("hex")!=="f8b10b1d8d60f05ecc9b7e47466ab2376921022e043c3901801d6dde77a7c6ac"){
  throw Error("unexpected upstream report");
}
console.log(JSON.stringify(review(JSON.parse(bytes)),null,2));
