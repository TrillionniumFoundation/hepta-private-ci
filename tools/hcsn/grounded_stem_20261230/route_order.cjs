#!/usr/bin/env node
'use strict';
const {join}=require('node:path');
const {readFileSync}=require('node:fs');
const {createHash}=require('node:crypto');
const hash=b=>createHash('sha256').update(b).digest('hex');
function pinned(path,sha) {
  const v=readFileSync(path);
  if(hash(v)!==sha) throw Error('digest '+path);
  return v;
}
const solver=pinned(join(__dirname,'route_belief.cjs'),
  'd83d2f743b331c7205c7acc8b8fd1c86c4eea04c1d4316be3e2fb6436422428a').toString('utf8');
const {loadInputs,check,add,triples,posterior}=Function('require','module',
  solver.slice(solver.indexOf('\n'))+
  '\nreturn Object.freeze({loadInputs,check,add,triples,posterior});'
)(require,Object.freeze({}));

function count(xs) {
  let v=0;
  for(let c of xs) v+=c==='+'?1:-1;
  return v;
}
function staticBelief(s) {
  const a=3n**BigInt(Math.abs(s)), b=2n**BigInt(Math.abs(s));
  return Math.sign(s)*Number(a-b)/Number(a+b);
}

function affine(x,time) {
  const dt=.02+.98/(1+Math.exp(-time));
  const y=.825-.25*x/Math.sqrt((x*x+1)/4+1e-6);
  const z=Math.exp(-y), gap=-Math.expm1(-y);
  const call=gap*gap*((469/2474)*(2+z)+(2944/11133)*(3+2*z+z*z))
              +(640/3711)*(y*Math.exp(-4*y)-gap);
  const put=(1+3*y)*Math.exp(-3*y), hit=(.625+.5*y)*z*z;
  const lam=.5+hit, eq=.5/lam, steady=(3*call+9*put+4*eq*hit)/16;
  const db=Math.exp(-.75*dt), da=Math.exp(-lam*dt);
  const u=Math.abs(lam-.75)*dt, ratio=u===0?1:-Math.expm1(-u)/u;
  const g=.75*.25*hit*dt*Math.exp(-Math.min(lam,.75)*dt)*ratio;
  return {db,da,g,rb:-Math.expm1(-.75*dt)*steady-g*eq,ra:-Math.expm1(-lam*dt)*eq};
}
const coeff=[-0.040821995586156845,-3.4552645683288574]
  .map(time=>[-1,0,1].map(x=>affine(x,time)));
function primitives(xs) {
  const hcsn=[],ewma=[];
  for(const q of coeff) {
    const pairs=[];
    for(const s of [1,-1]) {
      let b=.5, a=.5;
      for(let i=0;i<=xs.length;i++) {
        const x=i===xs.length?0:xs[i]==='+'?1:-1;
        const c=q[1+s*x];
        b=c.db*b+c.g*a+c.rb;
        a=c.da*a+c.ra;
      }
      pairs.push([b,a]);
    }
    hcsn.push(pairs[0][0]-pairs[1][0],pairs[0][1]-pairs[1][1]);
    let b=0,a=0;
    const {db,da}=q[1];
    for(let ch of xs) {
      const x=ch==='+'?1:-1;
      b=db*b+(1-db)*x; a=da*a-(1-da)*x;
    }
    ewma.push(db*b,da*a);
  }
  return {hcsn,ewma};
}
function challenge(rows,priors,bank,countFields){
  const methods=['prior','bank_u0','bank_u1','bank40','count28','count40'];
  const names=['hcsn','ewma'], fields={};
  for(let rep of names) {
    const b=bank.probes[rep], short=countFields.shared.accepted.find(v=>v.rep===rep);
    const full=countFields.grid.find(v=>v.rep===rep&&v.key==='count');
    const cfg=[[b['u0*m*m'],32],[b['u1*m*m'],512],[b.bank40,65535],[short,4107],[full,65535]];
    fields[rep]=cfg.map(([r,mask],i)=>({key:methods[i+1],w:r.positive_f32,
       terms:add.filter((_,j)=>mask&(1<<j))}));
  }
  const cubics=triples(4,3);
  function base(xs) {
    const u=primitives(xs), result={};
    for(let rep of names) {
      const h=u[rep]; result[rep]=[...h,...cubics.map(([a,b,c])=>h[a]*h[b]*h[c])];
    }
    return result;
  }
  const train_feature_max_error={};
  for(let rep of names) {
    train_feature_max_error[rep]=Math.max(...rows.flatMap(r=>base(r.observations)[rep].map(
      (v,i)=>Math.abs(v-r.features[rep][i]))));
    check(train_feature_max_error[rep]<=1e-12,'prior');
  }
  function predict(xs) {
    const t=count(xs),m=staticBelief(t),b=posterior(xs);
    const inputs=Array.from(xs,x=>x==='+'?1:-1);
    const w=inputs.map((x,i)=>3**(11-i)*4**i);
    const score={last:inputs[11],majority:t,unknown_bank:b,
     attention_uniform:t/12,
     attention_position:w.reduce((s,v,i)=>s+v*inputs[i],0)/w.reduce((s,v)=>s+v,0)};
    const h=base(xs);
    for(let rep of names) {
      score[rep+'.prior']=priors[rep][0]*h[rep][0];
      for(let f of fields[rep]) {
        const u=[...h[rep].slice(0,4),f.key.startsWith('count')?m:b];
        const x=[...h[rep],...f.terms.map(t=>t.reduce((v,i)=>v*u[i],1))];
        score[rep+'.'+f.key]=2*f.w.reduce((s,[j,k])=>s+k*x[j],0);
      }
    }
    return score;
  }
  const panel=Array.from({length:4096},(_,i)=>{
    const xs=i.toString(2).padStart(12,'0').replaceAll('0','-').replaceAll('1','+');
    return [xs,predict(xs)];
  });
  const keys=Object.keys(panel[0][1]);
  const absolute_scores=Object.fromEntries(keys.map(k=>{
    const a=panel.map(([_,r])=>Math.abs(r[k]));
    return [k,{minimum:Math.min(...a),within_1e_minus12:a.filter(t=>t<=1e-12).length}];
  }));
  function integrate(p,d,change) {
    const denominator=2n*d**12n*(change==='m'?10n**11n:1n);
    const correct={oracle:0n},vs_prior={},pairs={};
    for(let key of keys) {
      correct[key]=0n;
      if(key.includes('.'))vs_prior[key]=0n;
    }
    for(let m of methods)pairs[m]={disagree:0n,hcsn_only_correct:0n,ewma_only_correct:0n,
                                       hcsn_lower_risk:null,ewma_lower_risk:null};
    let total=0n;
    for(let [xs,r] of panel) {
      let a=1n,b=1n;
      for(let i=0;i<12;i++) {
        if(i>0 && change==='m')[a,b]=[9n*a+b,9n*b+a];
        if(i===change)[a,b]=[b,a];
        a*=xs[i]==='+'?p:d-p;
        b*=xs[i]==='-'?p:d-p;
      }
      total+=a+b;correct.oracle+=a>b?a:b;
      for(let key of keys) {
        correct[key]+=r[key]>0?a:b;
        if(key.includes('.')&&(r[key]>0)!==(r[key.split('.')[0]+'.prior']>0))vs_prior[key]+=a+b;
      }
      for(let m of methods) {
        const h=r['hcsn.'+m]>0,e=r['ewma.'+m]>0,z=pairs[m];
        if(h===e)continue;
        z.disagree+=a+b;
        z.hcsn_only_correct+=h?a:b;
        z.ewma_only_correct+=e?a:b;
        if(a!==b) {
          const k=h===(a>b)?'hcsn_lower_risk':'ewma_lower_risk';
          if(!z[k])z[k]={observations:xs,plus:a,minus:b};
        }
      }
    }
    check(total===denominator,'mass');
    for(let m of methods){
      const v=pairs[m];check(v.hcsn_only_correct+v.ewma_only_correct===v.disagree);
      check(v.hcsn_only_correct-v.ewma_only_correct===correct['hcsn.'+m]-correct['ewma.'+m]);
    }
    check(correct.majority===correct.attention_uniform);
    if(change===6)check(correct.majority*2n===denominator);
    if(change===null)check(correct.majority===correct.oracle);
    return {denominator,correct,vs_prior,pairs};
  }
  return {schema:'hepta.r3.order.v1',sequences:4096,
    protocol:'fb4c28215fa0d09b8878f51536bf4c47f33cc92e',
    train_feature_max_error,absolute_scores,families:{
      static:integrate(3n,5n,null),markov:integrate(3n,4n,'m'),
      half:integrate(9n,10n,6),late:integrate(3n,4n,10),early:integrate(3n,5n,2)}};
}

if(require.main===module) {
  const root=process.argv[2]||join(__dirname,'..');
  // Affine specialization above is valid only for these two frozen NPZs.
  // route_order.py independently inspects the weights and metadata.
  pinned(join(root,'evidence_cell_20261230/results/evidence_fast.npz'),
    '2a6eb28a552bd271ba29e3ef900fb633ddc42a9fa2ccd104740c776025f66187');
  pinned(join(root,'evidence_cell_20261230/results/evidence_slow.npz'),
    '7ddbc98a68bbb62259c8e8c4e1810e382b0ef2b9505729e82855ed96b580d316');
  const bank=JSON.parse(pinned(join(__dirname,'route_belief.json'),
    'e4bda66bf0508b812d2d6d76c353260956c95c5f8277b590a7b3ae6abbfa605a').toString('utf8'));
  const countFields=JSON.parse(pinned(join(__dirname,'route_count.json'),
    '9da2a8819951e1413db6ff4b2813417a3ec8b314265e26b56752644cee3377a6').toString('utf8'));
  const [rows,prior]=loadInputs(root);
  const report=challenge(rows,prior,bank,countFields);
  const json=JSON.stringify(report,(_,v)=>typeof v==='bigint'?'INT'+v:v)
      .replace(/"INT(\d+)"/g,'$1');
  process.stdout.write(json+'\n');
}
