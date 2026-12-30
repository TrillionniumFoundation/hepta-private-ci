'use strict';
const B=1n<<63n
function need(ok,code){if(!ok)throw Error(code)}
function gcd(a,b){while(b){let r=a%b;a=b;b=r}return a}
function rat(n,d){
 need(typeof n==='bigint'&&typeof d==='bigint'&&d>0n&&n>=0n,'range')
 let g=gcd(n,d);return [n/g,d/g]
}
function show(n,d){return rat(n,d).join('/')}
function vec(a){return Array.isArray(a)&&a.length>0&&a.length<=8}
function pack(p,b=B){
 need(vec(p),'dimension')
 need(typeof b==='bigint'&&b>0n&&b<(1n<<64n),'budget')
 let den=1n,s=0n
 for(let a of p){
   need(Array.isArray(a)&&a.length===2&&typeof a[0]==='bigint'&&typeof a[1]==='bigint','pair')
   let [u,v]=a
   need(v>0n&&u>=0n&&u<=v,'range')
   need(v<(1n<<8192n),'bits')
   need(gcd(u,v)===1n,'canonical')
   den=den/gcd(den,v)*v
   if(u)++s
 }
 let w=p.map(([u,v])=>u*(den/v))
 need(w.reduce((x,y)=>x+y,0n)===den,'sum')
 need(b>=s,'support')
 let r=w.map(x=>x*b),n=r.map(x=>!x?0n:x<den?1n:x/den)
 let d=b-n.reduce((x,y)=>x+y,0n)
 let delta=r.map((x,i)=>x-den*n[i])
 let order=n.map((_,i)=>i).sort((i,j)=>delta[i]===delta[j]?i-j:delta[i]>delta[j]?-1:1)
 for(let i of order)if(d>0n&&delta[i]>0n){n[i]++;d--}
 for(let i=0;i<n.length&&d<0n;i++){
   let k=n[i]>1n?n[i]-1n:0n
   if(k>-d)k=-d
   n[i]-=k;d+=k
 }
 let tv=0n
 for(let i=0;i<n.length;i++){
   let a=n[i]*den-r[i]
   need(a<den&&!!w[i]===!!n[i]&&n[i]>=0n,'allocation')
   if(a>0n)tv+=a
 }
 need(d===0n&&tv<=(s-1n)*den,'tv')
 return {counts:n,prior:n.map(x=>rat(x,b)),tv:rat(tv,den*b)}
}

function sum(w){return w.reduce((x,y)=>x+y,0n)}
function fractions(w,d=sum(w)){return w.map(x=>rat(x,d))}
function common(p,limit=64n){
 need(vec(p),'dimension')
 let den=1n
 for(let a of p){
  need(Array.isArray(a)&&a.length===2&&typeof a[0]==='bigint'&&typeof a[1]==='bigint','pair')
  let [u,v]=a
  need(v>0n&&u>=0n&&u<=v,'range')
  need(v<(1n<<limit),'input_bits')
  need(gcd(u,v)===1n,'canonical')
  den*=v/gcd(den,v)
 }
 let w=p.map(([u,v])=>u*(den/v))
 need(sum(w)===den,'sum')
 return {w,den}
}
// Single action. Entries are integer masses in next-state-major order, outcome fastest.
function predict(p,K,L,obs,reference=false){
 let {w,den}=common(p,reference?8192n:64n),N=w.length
 need(typeof L==='bigint'&&L>0n&&L<(1n<<64n),'kernel_den')
 need(Array.isArray(K)&&K.length===N&&Array.isArray(K[0]),'kernel_dim')
 let Y=K[0].length/N
 need(Number.isInteger(Y)&&Y>=1&&Y<=16,'outcome_dim')
 need(obs===null||(Number.isInteger(obs)&&obs>=0&&obs<Y),'unknown')
 for(let row of K){
   need(Array.isArray(row)&&row.length===N*Y,'kernel_dim')
   for(let x of row)need(typeof x==='bigint'&&x>=0n&&x<=L,'kernel_range')
   need(sum(row)===L,'kernel_sum')
 }
 let q=[],post=[]
 for(let y=0;y<Y;y++){
   let m=w.map((_,j)=>sum(w.map((u,i)=>u*K[i][Y*j+y])))
   q.push(rat(sum(m),den*L));post.push(sum(m)?fractions(m):null)
 }
 let posterior=obs===null?null:post[obs]
 return {q,post,posterior,status:obs===null?'PREDICTED_ONLY':posterior?'UPDATED':'SUPPORT_MISMATCH'}
}
function distance(p,z){
 let {w:a,den:b}=common(p,8192n),{w:c,den:d}=common(z,8192n)
 need(a.length===c.length,'dimension')
 let gap=sum(a.map((x,i)=>x*d>c[i]*b?x*d-c[i]*b:0n))
 return rat(gap,b*d)
}
function equal(x,y){return x[0]===y[0]&&x[1]===y[1]}
function check(){
 const cases={}
 let p=fractions([2n,3n]),K=[[6n,0n,2n,4n],[3n,3n,0n,6n]]
 let manual=predict(p,K,12n,0)
 need(equal(manual.q[0],rat(5n,12n))&&equal(manual.post[0][0],rat(21n,25n))&&equal(manual.post[1][0],rat(9n,35n)),'manual')
 cases.manual={q:manual.q.map(x=>x.join('/')),post:manual.post.map(v=>v.map(x=>x.join('/')))}
 let D=(1n<<32n)+1n,den=D*D-D+1n
 let nonclosed=predict(fractions([1n,D-1n]),[[1n,D-1n,0n,0n],[0n,0n,D,0n]],D,0)
 need(equal(nonclosed.posterior[0],rat(1n,den))&&den.toString(2).length===65,'counterexample')
 cases.nonclosed={D:String(D),observedProbability:nonclosed.q[0].join('/'),first:nonclosed.posterior[0].join('/'),bits:65}
 let b=fractions(Array(7).fill(1n).concat(B-7n))
 let a=b.map((_,i)=>b.map((_,j)=>i>=6?(i===j?B:0n):i===j?1n:j===6?B-1n:0n))
 let c=b.map((_,i)=>b.flatMap((_,j)=>[i===j&&i<7?1n:0n,i===j&&i===7?1n:0n]))
 let z=predict(b,a,B,0).posterior,h=pack(z)
 need(equal(distance(z,h.prior),rat(6n*(B-1n),B*B))&&equal(distance(h.prior,b),[0n,1n]),'reachable')
 let truth=predict(z,c,1n,0,true),live=predict(h.prior,c,1n,0)
 let d=distance(truth.posterior,live.posterior)
 need(equal(d,rat(6n*(B-1n),7n*B))&&equal(truth.q[0],rat(7n,B))&&equal(truth.q[0],live.q[0]),'sharp')
 cases.rare={B:String(B),initialTV:h.tv.join('/'),q:live.q[0].join('/'),conditionalTV:d.join('/'),upperBoundAttained:true,exactDenominatorBits:z[0][1].toString(2).length}
 let zero=predict([[1n,1n]],[[1n,0n]],1n,1),pred=predict([[1n,1n]],[[1n,0n]],1n,null)
 need(zero.status==='SUPPORT_MISMATCH'&&zero.posterior===null&&pred.status==='PREDICTED_ONLY'&&pred.posterior===null,'status')
 let errors={}
 function reject(code,fn){try{fn()}catch(e){need(e.message===code,'unexpected '+e.message);errors[code]=(errors[code]||0)+1;return}throw Error('accepted '+code)}
 reject('input_bits',()=>common(nonclosed.posterior))
 reject('input_bits',()=>predict(z,c,1n,0))
 reject('dimension',()=>pack([]))
 reject('dimension',()=>pack(Array(9).fill([1n,9n])))
 reject('pair',()=>pack([[0.5,1n]]))
 reject('pair',()=>pack([[true,1n]]))
 reject('range',()=>pack([[1n,0n]]))
 reject('range',()=>pack([[-1n,1n]]))
 reject('range',()=>pack([[2n,1n]]))
 reject('bits',()=>pack([[1n,1n<<8192n]]))
 reject('canonical',()=>pack([[2n,2n]]))
 reject('sum',()=>pack([[1n,2n]]))
 reject('support',()=>pack(p,1n))
 reject('budget',()=>pack(p,0n))
 reject('budget',()=>pack(p,1n<<64n))
 reject('budget',()=>pack(p,17))
 reject('kernel_den',()=>predict(p,K,1n<<64n,0))
 reject('kernel_dim',()=>predict(p,[K[0]],12n,0))
 reject('kernel_dim',()=>predict(p,[K[0],[1n]],12n,0))
 reject('outcome_dim',()=>predict([[1n,1n]],[Array(17).fill(1n)],17n,0))
 reject('kernel_range',()=>predict([[1n,1n]],[[-1n,2n]],1n,0))
 reject('kernel_sum',()=>predict([[1n,1n]],[[0n,0n]],1n,0))
 reject('unknown',()=>predict(p,K,12n,2))
 reject('unknown',()=>predict(p,K,12n,false))
 need(equal(pack([[1n,1n]]).tv,[0n,1n]),'single')
 let tie=pack([[1n,2n],[1n,2n]],3n).counts
 need(tie[0]===2n&&tie[1]===1n,'tie')
 let top=1n<<8191n
 need(pack([[1n,top],[top-1n,top]]).counts[0]===1n,'boundary')

 function enumerate(k,total){
   if(k===1)return [[total]]
   let out=[]
   for(let n=0n;n<=total;n++)for(let v of enumerate(k-1,total-n))out.push([n,...v])
   return out
 }
 let quant={checked:0,alternatives:0,zeroLoss:0,nonunique:0},Krows=enumerate(4,3n)
 // All four-state p with denominator 23 against all support-preserving denominator-eight allocations.
 let destinations=enumerate(4,8n)
 for(let w of enumerate(4,23n)){
   let p=fractions(w),v=pack(p,8n),good=0
   common(v.prior)
   need(equal(distance(p,v.prior),v.tv),'tv mismatch')
   if(!v.tv[0])quant.zeroLoss++
   for(let f of destinations){
     if(!f.every((x,i)=>!!x===!!w[i]))continue
     quant.alternatives++
     let d=sum(w.map((x,i)=>x*8n>f[i]*23n?x*8n-f[i]*23n:0n))
     let dx=d*v.tv[1]-v.tv[0]*184n
     need(dx>=0n,'not optimal')
     if(dx===0n)good++
   }
   need(good>0,'not feasible')
   if(good>1)quant.nonunique++
   quant.checked++
 }
 let sharp={all:0,positive:0,one_zero:0,both_zero:0,nontrivial_equal:0,violations:0}
 // Both priors binary, denominator 7. Each action row is a four-way composition of 3.
 for(let r of Krows)for(let s of Krows)for(let y=0;y<2;y++){
    let table=enumerate(2,7n).map(([u,v])=>{
      let l=r[y]*u+s[y]*v,h=r[y+2]*u+s[y+2]*v
      return {u,l,h,q:l+h}
    })
    for(let a of table)for(let b of table){
      sharp.all++
      if(!a.q||!b.q){if(!a.q&&!b.q)sharp.both_zero++;else sharp.one_zero++;continue}
      sharp.positive++
      let abs=n=>n<0n?-n:n
      let left=abs(a.l*b.q-b.l*a.q)*(a.q>b.q?a.q:b.q),right=abs(a.u-b.u)*3n*a.q*b.q
      if(left>right)sharp.violations++
      if(left===right&&right>0n)sharp.nontrivial_equal++
    }
 }
 need(!sharp.violations&&sharp.nontrivial_equal>0&&sharp.all===51200,'conditional')
 return {cases,zero:zero.status,noObservation:pred.status,negativeCount:Object.values(errors).reduce((x,y)=>x+y,0),errors,quant,sharp}
}
if(typeof module!=='undefined'&&module.exports){
 module.exports={pack,predict,check}
 if(require.main===module)process.stdout.write(JSON.stringify(check(),null,1)+'\n')
}
