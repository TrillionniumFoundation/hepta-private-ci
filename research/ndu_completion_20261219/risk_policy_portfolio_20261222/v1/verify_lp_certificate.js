"use strict";
function verifyPortfolioLP(lp) {
 const w={normalizations:0,gcd_iterations:0,comparisons:0,integer_products:0,checks:0,max_bits:0};
 const out={schema:"hepta.risk-policy-portfolio.lp-verification.v1",complete:false,first_error:null,prefix:[],work:w};
 function must(ok,s){if(++w.checks>65536)throw Error("verification_check_cap");if(!ok)throw Error(s);}
 function bound(n){const b=(n<0n?-n:n).toString(2).length;w.max_bits=Math.max(w.max_bits,b);must(b<=256,"verification_integer_cap");return n;}
 function product(a,b){must(++w.integer_products<=8192,"verification_product_cap");return bound(a*b);}
 function norm(n,d){must(++w.normalizations<=2048,"verification_rational_cap");bound(n);bound(d);must(d>0n,"verification_denominator");
  let x=n<0n?-n:n,y=d;while(y){must(++w.gcd_iterations<=16384,"verification_gcd_cap");const r=x%y;x=y;y=r;}return{n:n/x,d:d/x};
 }
 function parse(s){must(typeof s==="string"&&s.length<=156&&/^-?(0|[1-9][0-9]*)(\/[1-9][0-9]*)?$/.test(s),"verification_rational_input");const a=s.split("/");return norm(BigInt(a[0]),a.length===1?1n:BigInt(a[1]));}
 const zero={n:0n,d:1n},one={n:1n,d:1n};
 const plus=(a,b)=>norm(bound(product(a.n,b.d)+product(b.n,a.d)),product(a.d,b.d));
 const times=(a,b)=>norm(product(a.n,b.n),product(a.d,b.d));
 function compare(a,b){w.comparisons++;const x=product(a.n,b.d),y=product(b.n,a.d);return x<y?-1:x>y?1:0;}
 const total=a=>a.reduce(plus,zero),dot=(a,b)=>total(a.map((x,i)=>times(x,b[i])));
 const text=x=>x.d===1n?String(x.n):String(x.n)+"/"+String(x.d);
 try{
  must(lp&&Number.isInteger(lp.dimension)&&lp.dimension>=1&&lp.dimension<=4,"verification_dimension");
  const d=lp.dimension;
  must(Array.isArray(lp.rows)&&lp.rows.length>=d&&lp.rows.length<=15,"verification_rows");
  const rows=lp.rows.map(r=>{must(Array.isArray(r.a)&&r.a.length===d,"verification_row_shape");return{a:r.a.map(parse),b:parse(r.b)};});
  must(Array.isArray(lp.x)&&lp.x.length===d&&Array.isArray(lp.weights)&&lp.weights.length===d,"verification_primal_shape");
  const x=lp.x.map(parse),weights=lp.weights.map(parse);
  must(weights.every(q=>compare(q,zero)>=0)&&compare(total(weights),one)===0,"verification_simplex");
  for(let i=0;i<d-1;i++)must(compare(weights[i],x[i])===0,"verification_weight_x");
  must(Array.isArray(lp.objective)&&lp.objective.length===d,"verification_objective_shape");
  const c=lp.objective.map(parse);for(let i=0;i<d;i++)must(compare(c[i],i===d-1?one:zero)===0,"verification_objective_identity");
  for(let i=0;i<rows.length;i++){must(compare(dot(rows[i].a,x),rows[i].b)<=0,"verification_primal_constraint");out.prefix.push({stage:"primal_row",row:i});}
  must(lp.dual&&Array.isArray(lp.dual.multipliers)&&lp.dual.multipliers.length===rows.length,"verification_dual_shape");
  const y=lp.dual.multipliers.map(parse);must(y.every(q=>compare(q,zero)>=0),"verification_dual_sign");
  for(let j=0;j<d;j++){must(compare(total(rows.map((r,i)=>times(y[i],r.a[j]))),c[j])===0,"verification_dual_column");out.prefix.push({stage:"dual_column",column:j});}
  const primal=dot(c,x),dual=total(rows.map((r,i)=>times(y[i],r.b)));
  must(compare(primal,dual)===0&&compare(primal,parse(lp.value))===0&&compare(dual,parse(lp.dual.objective))===0,"verification_zero_gap");
  out.value=text(primal);out.rows=rows.length;out.dimension=d;out.complete=true;
 }catch(e){out.complete=false;out.first_error={type:e.name||"Error",message:String(e.message||e)};}
 return out;
}
