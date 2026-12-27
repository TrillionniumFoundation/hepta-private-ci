(() => {
"use strict";
/* Parent arithmetic unchanged: row cap64->96, retained failed-width/attempt and caller work checkpoints. */
const Q=16777216n, WIDTH=384, MAX_BITS=8192;
function need(ok,msg){if(!ok)throw Error(msg);}
function abs(x){return x<0n?-x:x;}
function bits(x){return abs(x).toString(2).length;}
function tick(w,k,n=1){w[k]=(w[k]||0)+n;need(w[k]<=10000000,"bounded counter:"+k);}
function track(w,k,x){const b=bits(x);w[k]=Math.max(w[k]||0,b);need(b<=MAX_BITS,"bounded BigInt:"+k);}
function rne(n,d,w,k){
 need(d>0n,"positive RNE denominator");if(w)tick(w,k||"rne");
 let a=abs(n),q=a/d,r=a%d;
 if(2n*r>d||(2n*r===d&&(q&1n)===1n))q++;
 return n<0n?-q:q;
}
function gramCompile(packets,ids,rhs,name,attempt,checkpoint){
 need(ids.length===rhs.length&&ids.length>0&&ids.length<=96,"Gram dimensions");
 const w={},n=ids.length;
 need(attempt&&typeof attempt==="object"&&!Array.isArray(attempt),"explicit attempt record");
 need(typeof checkpoint==="function","bounded caller checkpoint");
 attempt.work=w;attempt.phase="inputs";attempt.positive_pivots=[];
 function progress(phase,index){attempt.phase=phase;attempt.index=index;checkpoint();}
 progress("inputs",0);
 const X=ids.map(id=>{
  need(Number.isInteger(id)&&id>=0&&id<packets.length,"packet id");
  const row=packets[id].values;
  need(row.length===WIDTH&&row.every(x=>Number.isInteger(x)&&Math.abs(x)<=Number(Q)),"Q24 packet");
  return row.map(BigInt);
 });
 const h=rhs.map(x=>{need(Number.isInteger(x),"integer response ticks");return BigInt(x);});
 const G=Array.from({length:n},()=>Array(n).fill(0n));
 for(let i=0;i<n;i++)for(let j=i;j<n;j++){
  if(i===j)progress("gram",i);
  let v=0n;for(let k=0;k<WIDTH;k++){v+=X[i][k]*X[j][k];tick(w,"gram_dot_multiplies");}
  G[i][j]=G[j][i]=v;tick(w,"gram_dots");track(w,"gram_max_bits",v);
 }
 const A=G.map((row,i)=>row.concat([h[i]]));let prev=1n;
 const pivots=[];
 for(let k=0;k<n;k++){
  progress("fraction_free",k);
  const pivot=A[k][k];attempt.current_pivot=pivot.toString();
  need(pivot>0n,"positive leading Gram pivot");
  pivots.push(pivot.toString());attempt.positive_pivots.push(pivot.toString());tick(w,"fraction_free_pivots");
  for(let i=0;i<n;i++)if(i!==k){
   const aik=A[i][k];
   for(let j=0;j<=n;j++)if(j!==k){
    const numerator=pivot*A[i][j]-aik*A[k][j];
    tick(w,"fraction_free_multiplies",2);tick(w,"fraction_free_subtractions");
    track(w,"max_predivision_bits",numerator);
    need(numerator%prev===0n,"fraction-free exact division");
    tick(w,"fraction_free_remainder_checks");A[i][j]=numerator/prev;
    tick(w,"fraction_free_divisions");track(w,"max_matrix_entry_bits",A[i][j]);
   }
   A[i][k]=0n;
  }
  prev=pivot;
 }
 const det=A[0][0];need(det>0n,"positive Gram determinant");
 for(let i=0;i<n;i++)for(let j=0;j<n;j++)need(A[i][j]===(i===j?det:0n),"fraction-free diagonal determinant");
 const numerator=A.map(row=>row[n]);
 for(let i=0;i<n;i++){
  progress("exact_residual",i);
  let v=0n;for(let j=0;j<n;j++){v+=G[i][j]*numerator[j];tick(w,"independent_gram_residual_multiplies");}
  need(v===h[i]*det,"independent exact G*y=h residual");tick(w,"exact_gram_residual_rows");
 }
 const weights=[];let roundError=0n;
 for(let k=0;k<WIDTH;k++){
  progress("right_inverse",k);
  let v=0n;for(let i=0;i<n;i++){v+=X[i][k]*numerator[i];tick(w,"right_inverse_multiplies");}
  const p=rne(Q*v,det,w,"coefficient_rne");tick(w,"q24_scale_multiplies");
  need(abs(p)<=Q,"bounded rounded coefficient");
  const err=abs(p*det-Q*v);
  need(2n*err<=det,"half-tick coefficient error");roundError=err>roundError?err:roundError;
  weights.push(Number(p));
 }
 let normNum=0n;for(let i=0;i<n;i++){normNum+=h[i]*numerator[i];tick(w,"minimal_norm_multiplies");}
 need(normNum>=0n,"nonnegative exact minimal norm");
 let sq=0n,l1=0n,max=0n;
 for(const p0 of weights){const p=BigInt(p0);sq+=p*p;l1+=abs(p);max=max>abs(p)?max:abs(p);tick(w,"rounded_norm_multiplies");}
 progress("completed",n);
 return {name,packet_ids:ids,response_ticks:rhs,weights_q24:weights,
  exact_right_inverse:{gram_dimension:n,denominator:det.toString(),solution_numerators:numerator.map(String),
   exact_residual_rows:n,minimum_weight_l2_squared:[normNum.toString(),det.toString()],
   positive_pivot_count:pivots.length,first_pivot:pivots[0],last_pivot:pivots[pivots.length-1]},
  rounded:{l2_squared_q48:sq.toString(),l1_q24:l1.toString(),max_abs_q24:max.toString(),coefficient_error_ticks:[roundError.toString(),det.toString()]},
  arithmetic:w};
}
return {Q:Number(Q),rne,gramCompile};
})()
