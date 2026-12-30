// Independent integer check. Call with JSON-parsed aggregate after verifying its SHA256.
function auditRoster(source){
  const need=(b,s)=>{if(!b)throw Error(s)};
  const all=source.summary,old=all.field.rows,N=old.n,J=old.joint,C=old.clear;
  need(source.split==='train'&&N===23385&&J===12961&&C===12638,'wrong roster');
  const U=[[-2,-2,-2,-1,-1,-1,0],[-2,-1,0,-2,-1,0,0]].map(row=>row.map(BigInt));
  const sum=a=>a.reduce((x,y)=>x+y,0n),abs=x=>x<0n?-x:x;
  function moments(table){
    const n=sum(table),mu=[],a=[];
    for(let j=0;j<2;++j){
      const m=sum(table.map((x,i)=>x*U[j][i]));
      mu.push(m);
      a.push(4n*n*n+n*sum(table.map((x,i)=>x*U[j][i]*U[j][i]))-m*m);
    }
    return [2n*(mu[1]-mu[0]),a[1],a[0],4n*n]
  }
  const cmp=(a,b)=>a>b?1:a<b?-1:0;
  function exactSign([a,b,c]){
    if(a<0n)return -exactSign([-a,c,b]);
    const z=b-c-a*a;return z<0n?1:cmp(4n*a*a*c,z*z);
  }
  function sqrt(a){
    let q=1n<<BigInt((a.toString(2).length+1)>>1);
    while((q+a/q)/2n<q)q=(q+a/q)/2n;
    need(q*q<=a&&(q+1n)*(q+1n)>a,'sqrt');return q;
  }
  const scale=1n<<90n;
  function bracket(table){
    const [a,b,c,n]=moments(table),z=a*scale+sqrt(c*scale*scale)-sqrt(b*scale*scale);
    return [z-1n,z+1n,n*scale]
  }
  const wins=c=>c[1]+c[2]+c[5];
  function shifted(c,t,u){
    const v=c.map(x=>x*u),j=c[3]?3:0;
    need(c[j]>0n&&t>=0n&&t<=wins(c)*u&&50n*wins(c)<=sum(c)&&50n*abs(moments(c)[0])<=4n*sum(c),'domain');
    for(const i of [2,1,5]){const h=v[i]<t?v[i]:t;v[i]-=h;v[j]+=h;t-=h}
    need(t===0n,'residual');return v
  }
  function threshold(c){
    const p=wins(c),n=sum(c),k=1n<<52n;let l=0n,h=k;
    need(exactSign(moments(c))>0&&exactSign(moments(shifted(c,p,1n)))<=0,'endpoints');
    if(!c[3])return [p*k,p*k,n*k];
    while(l+1n<h){
      const mid=(l+h)>>1n;
      if(exactSign(moments(shifted(c,p*mid,k)))>0)l=mid;else h=mid
    }
    return [l*p,h*p,n*k]
  }
  let grid=0;
  for(const small of [[239,1,1,1,3,2,3],[240,1,1,0,3,2,3],[239,0,2,1,3,2,3]]){
    const s=small.map(BigInt);let vec=new Set([s.join(',')]);
    for(let t=0;t<=4;t++){
      if(t)for(let prior of [...vec]){
        let a=prior.split(',').map(BigInt);
        for(let i=0;i<7;i++)if(a[i]>0n)for(let j=0;j<7;j++)if(i!==j&&s[j]){
          a[i]--;a[j]++;vec.add(a.join(','));a[i]++;a[j]--;
        }
      }
      const witness=shifted(s,BigInt(t),1n);
      need(vec.has(witness.join(',')),'vertex not in grid');
      const ref=bracket(witness);
      for(const state of vec){
        const val=bracket(state.split(',').map(BigInt));
        need(val[1]>=ref[0]&&ref[2]===val[2],'grid falsification');grid++;
      }
    }
  }
  const report={scope:'post_hoc_aggregate_only',grid_vectors:grid,
    format:'Each bracket is [lower numerator,upper numerator,common denominator].',
    results:{}};
  for(let key of Object.keys(all)){
    if(key==='field')continue;
    let row=all[key],w=row.pairs.joint.won,l=row.pairs.joint.lost,g=row.pairs.clear.won;
    need(!row.pairs.clear.lost && row.rows.joint===J-l+w&&row.rows.clear===C+g,'margins');
    let cut=[],base,stress={};
    for(let t=Math.max(0,g-J+C+l);t<=Math.min(w,g);t++){
      const c=[N-J-w,w-t,t,l,J-C-l-g+t,g-t,C].map(BigInt);
      need(sum(c)===BigInt(N)&&c.every(x=>x>=0n),'mass');
      if(!base)base=bracket(c);
      need(bracket(c).join(',')===base.join(','),'same means');
      cut.push(threshold(c));
      for(const den of [2000n,1000n,200n,100n]){
        const v=bracket(shifted(c,BigInt(N)<wins(c)*den?BigInt(N):wins(c)*den,den));
        if(!stress[den]||v[0]<stress[den][0])stress[den]=v
      }
    }
    const direct=cut.at(-1);
    cut.sort((a,b)=>cmp(a[0],b[0]));
    report.results[key]={tables:cut.length,joint_TV_break:[w-l,l?2*N:N],
      combined_fee_break:base,combined_min_TV_break:cut[0],combined_max_TV_break:cut.at(-1),
      direct_TV_break:direct,fee_unmeasured_decision:'reject',stress_at_reciprocal_or_witness:stress};
  }
  return JSON.stringify(report,(k,v)=>typeof v==='bigint'?String(v):v,1)+'\n'
}
// Exact bounds for mixture contamination. Uses the same data and target as auditRoster.
function contamination(source) {
  const n=BigInt(source.summary.field.rows.n),d=1n<<60n;
  const sign=(x,a,b)=>{
    // x + sqrt(b) - sqrt(a)
    if(x<0n)return -sign(-x,b,a);
    const z=a-b-x*x;
    return z<0n?1:(4n*x*x*b>z*z?1:4n*x*x*b===z*z?0:-1);
  }
  const mat=(s,id,k)=>{
    const j=BigInt(s.joint),c=BigInt(s.clear);
    const u=(-2n*n+j+c)*(d-k)+n*id*k,
          v=(4n*n-3n*j-c)*(d-k)+n*id*id*k;
    return [u,4n*(n*d)**2n+n*d*v-u*u];
  }
  function bound(r,id){
    const at=(k)=>{
      let [x,a]=mat(r,-2n,k),[y,b]=mat(source.summary.field.rows,id,k);
      return sign(2n*(x-y),a,b);
    }
    let l=0n,h=d/50n;
    if(at(l)<=0||at(h)>=0)throw Error('boundary');
    while(l+1n<h){let m=(l+h)>>1n;if(at(m)>0)l=m;else h=m}
    return [String(l),String(h),String(d)];
  }
  const results={};
  for(let [a,x]of Object.entries(source.summary)){
    if(a==='field')continue;
    const gain=BigInt(x.rows.joint-source.summary.field.rows.joint);
    results[a]={arbitrary:bound(x.rows,0n),no_clear_loss:bound(x.rows,-1n),joint:[String(gain),String(gain+n)]};
  }
  return results;
}
const fs=require("fs"),path=require("path"),crypto=require("crypto");
const p=process.argv[2]||path.join(__dirname,"..","blocks","landing","landing_train.json");
const buf=fs.readFileSync(p);
if(crypto.createHash("sha256").update(buf).digest("hex")!=="8f8b79f48ebbc3ff42b5f2a0dfdbffdabbeb39aa88263a8496f6f379e6b22d01")throw Error("source identity");
const source=JSON.parse(buf.toString("utf8"));
const out=JSON.parse(auditRoster(source));
out.mixture=contamination(source);
process.stdout.write(JSON.stringify(out,null,1)+"\n");
