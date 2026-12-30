import {readFileSync,writeFileSync,lstatSync} from 'node:fs';
import {join} from 'node:path';
import {unpack,digest,need,source,restore,gates,recurrent,linear_logits,logitsToOutput,paired} from './history_probe.mjs';
// Fixed 16x thinning of Hermite knots. Keep FP32 ordinates and slopes only.
// Commit to stride 16 for both operators. No labels, fitting or model selection.
function pack(table){
 const words=new Float32Array(1034);
 const keys=['epsilon_scaled','risk_limit','risk_end','risk_tail_rate','call_distance_limit','diffusion_scale','call_end','call_tail_rate','risk_step','call_step'];
 keys.forEach((k,i)=>words[i]=table[k].arr[0]*(i>=8?16:1));
 for(let j=0;j<2;j++){
  const c=table[j?'call_coeff':'risk_coeff'].arr;
  need(c.length===4*4096,'source shape');
  for(let i=0;i<256;i++)for(let a=0;a<2;a++)words[10+j*512+256*a+i]=c[(3-a)*4096+16*i];
 }
 return words;
}
function decode(words,reference){
 need(words.length===1034&&words.BYTES_PER_ELEMENT===4&&words.every(Number.isFinite),'direct operator');
 const [eps,rLimit,rEnd,rRate,dLimit,scale,cEnd,cRate,dr,dc]=words;
 const cubic=(t,v,w,h,g)=>v+(w-v)*t*t*(3-2*t)+t*(1-t)*((1-t)*h-t*g);
 const fixed=(x,base,dx,end,m)=>{
  const i=Math.max(0,Math.min(255,Math.floor(x/dx))),p=i+base;
  return cubic((x-i*dx)/dx,words[p],i===255?end:words[p+1],dx*words[p+256],dx*(i===255?m:words[p+257]));
 };
 function risk(z){
  const x=Math.abs(z);
  const R=x<eps?cubic(x/eps,1,words[10],0,eps*words[266]):
    x>rLimit?rEnd*Math.exp((rLimit-x)*rRate):fixed(x-eps,10,dr,rEnd,-rRate*rEnd);
  return z<0?.5*R:1-.5*R;
 }
 function call(z){
   if(z>=0)return 0;
   let d=-z*scale;
   return d>dLimit?1-(1-cEnd)*Math.exp((dLimit-d)*cRate):
       fixed(Math.log1p(-z),522,dc,cEnd,cRate*(1-cEnd)*(scale+dLimit));
 }
 // The second unperturbed run is routed through the comparator slot of the fixed recurrence.
 return {risk,call,ordinary:reference.risk,alt:reference.call};
}
function checkpack(j,io,progress=()=>{}){
 const {record,raw,byhash}=io,r=record(j?18004:17999),m=record(j?18003:17998);
 const F=restore(j,io,m),a=F.tensors,K=j?10:4;
 const by=byhash(829+51*j,879+51*j),pb=byhash(1311+50*j,1360+50*j);
 const fixed=unpack(raw(2949)).tensors,words=pack(fixed),baseline=gates(fixed);
 const gate=decode(words,baseline),linear=by(r.linear_reference.checkpoint_sha256).tensors;
 const rows={};
 for(let run of r.runs){
   if(run.kind!=='full_hx')continue;
   const ck=by(run.checkpoint_sha256).tensors,z=pb(run.prediction_sha256).tensors;
   for(let split of ['validation','test','corrupted_test']){
     const Y=a[split+'_y'].arr,x=a[split+'_x'].arr,n=Y.length;
     const L=run.regime==='dynamic_head'?null:linear_logits(x,K,linear);
     let both=recurrent(ck,gate,x,L,K,n),reference=both.gate_swap,w=both.full;
     const u=logitsToOutput(w,Y,K),v=logitsToOutput(reference,Y,K),orig=logitsToOutput(z[split].arr,Y,K);
     need(paired(v,orig).different===0,'reference drift');
     const row=(rows[[run.regime,split]]??={n:0,logits:0,max_logit_delta:0,absolute_sum:0,corrected:0,regressed:0,changed:0,max_loss_delta:0,sufficient_margin:0});
     row.max_loss_delta=Math.max(row.max_loss_delta,Math.abs(u.loss-v.loss));
     const c=paired(u,v);
     row.corrected+=c.wins;row.regressed+=c.losses;row.changed+=c.different;row.n+=n;row.logits+=w.length;
     for(let i=0;i<n;i++){
       let alt=-Infinity,xmax=0,s=0;
       for(let k=0;k<K;k++){
         let ix=i*K+k,d=Math.abs(w[ix]-reference[ix]);
         if(k!==v.winners[i])alt=Math.max(alt,reference[ix]);
         xmax=Math.max(d,xmax);s+=d;
       }
       row.max_logit_delta=Math.max(row.max_logit_delta,xmax);row.absolute_sum+=s;
       if(reference[i*K+v.winners[i]]-alt>2*xmax)row.sufficient_margin++;
     }
   }
   progress([m.dataset,run.regime,run.seed]);
 }
 return {dataset:m.dataset,sha256:digest(new Uint8Array(words.buffer)),bytes:words.byteLength,rows};
}
function summary(tests){
 const q={examples:0,logits:0,max_logit_delta:0,mae:0,max_loss_delta:0,corrected:0,regressed:0,changed:0,sufficient_margin:0};
 need(tests[0].sha256===tests[1].sha256,'encoding');
 for(let t of tests)for(let u of Object.values(t.rows)){
   q.examples+=u.n;q.logits+=u.logits;
   q.max_logit_delta=Math.max(q.max_logit_delta,u.max_logit_delta);
   q.max_loss_delta=Math.max(q.max_loss_delta,u.max_loss_delta);
   q.mae+=u.absolute_sum;
   for(let k of ['corrected','regressed','changed','sufficient_margin'])q[k]+=u[k];
 }
 q.mae/=q.logits;need(q.examples===50000&&q.logits===350000,'coverage');
 return {summary:q,tests};
}

const [mapPath,cache,target]=process.argv.slice(2);
if(!target)throw Error('use node history_operator_test.mjs LOCAL_MAP CACHE NEW_OUTPUT');
const [map]=JSON.parse(readFileSync(mapPath,'utf8'));
function reader(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid identity');
 const f=join(cache,oid),st=lstatSync(f);
 if(!st.isFile()||st.isSymbolicLink()||st.size>2625000)throw Error('invalid cache file');
 return readFileSync(f).toString('base64');
}
const io=source(map,reader);
const words=pack(unpack(io.raw(2949)).tensors);
const key=digest(new Uint8Array(words.buffer));
need(key==='081fbe7e3837bb4da1e8ced230e74393e0f2201c459c2bf345e7594f41b30150','word order or rounding');
if(target==='--pack-only')console.log(key,words.byteLength);
else writeFileSync(target,JSON.stringify(summary([checkpack(0,io),checkpack(1,io)]),null,2)+'\n',{flag:'wx'});
