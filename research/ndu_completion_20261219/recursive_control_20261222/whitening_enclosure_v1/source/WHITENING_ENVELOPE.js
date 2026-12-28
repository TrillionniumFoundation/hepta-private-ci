"use strict";
function createWhiteningEnvelope(A) {
  const Q=1n<<24n,zero=A.zero,one=A.one;
  const limits=Object.freeze({cases:9,decoded_words:4096,component_steps:4096,grid_roundings:262144,
    driver_dimension:32,utility_dimension:8,precisions:Object.freeze([64,128])});
  const work={cases:0,decoded_words:0,shadow_rows:0,shadow_components:0,residual_rows:0,
    interval_levels:0,component_steps:0,grid_roundings:0,exact_fallback_rows:0,first_error:null};
  let pending=null;
  const pack=A.pack,packInterval=A.packInterval;
  function charge(k){A.need(work[k]<limits[k],"whitening work cap "+k);work[k]++;}
  function invalid(code,message){const e=new Error(message);e.classification="invalid_input";e.code=code;throw e;}
  function requireInput(v,code,s){if(!v)invalid(code,s);}
  const abs=x=>A.cmp(x,zero)<0?A.neg(x):x;
  const eq=A.equal;
  function word(raw) {
    requireInput(typeof raw==="string"&&/^[0-9a-f]{16}$/.test(raw),"Word","canonical binary64 word");
    charge("decoded_words");const w=BigInt("0x"+raw),e=Number((w>>52n)&2047n),f=w&((1n<<52n)-1n);
    requireInput(e!==2047,"NonFinite","nonfinite binary64 input");
    const m=e===0?f:(1n<<52n)+f,shift=e===0?-1074:e-1075,sign=(w>>63n)===0n?1n:-1n;
    const exact=shift>=0?A.rat(sign*(m<<BigInt(shift))):A.rat(sign*m,1n<<BigInt(-shift));
    const view=new DataView(new ArrayBuffer(8));view.setBigUint64(0,w,false);
    return {raw,exact,number:view.getFloat64(0,false)};
  }
  function numberWord(x) {
    A.need(Number.isFinite(x),"finite reference shadow");
    const view=new DataView(new ArrayBuffer(8));view.setFloat64(0,x===0?0:x,false);
    return view.getBigUint64(0,false).toString(16).padStart(16,"0");
  }
  function admit(c) {
    requireInput(c&&typeof c.name==="string"&&c.name.length<=96,"Name","case name");
    requireInput(c.profile&&typeof c.profile==="object","InvalidProfile","profile object");
    const p=c.profile,n=p.driver_dimension,m=p.utility_dimension;
    requireInput(Number.isSafeInteger(n)&&n>=1&&n<=32&&Number.isSafeInteger(m)&&m>=1&&m<=8,"Dimension","original finite dimensions");
    const bound=word(p.maximum_absolute_z);
    requireInput(A.cmp(bound.exact,zero)>0&&A.cmp(bound.exact,A.rat(1n<<29n))<=0,"InvalidProfile","original maximum absolute Z range");
    requireInput(Array.isArray(c.source)&&c.source.length===m&&c.source.every(r=>Array.isArray(r)&&r.length===n),"Dimension","source dimensions");
    const source=c.source.map(row=>row.map(word));
    for(const row of source)for(const v of row)requireInput(A.cmp(abs(v.exact),bound.exact)<=0,"CoefficientBound","source original coefficient bound");
    let lower=[];
    if(p.coordinates==="OriginalIncrement")requireInput(Array.isArray(p.lower)&&p.lower.length===0,"InvalidProfile","original coordinates have no whitening matrix");
    else {
      requireInput(p.coordinates==="WhitenedIncrement"&&Array.isArray(p.lower)&&p.lower.length===n&&p.lower.every(r=>Array.isArray(r)&&r.length===n),"InvalidProfile","lower transform shape");
      lower=p.lower.map(row=>row.map(word));
      for(let i=0;i<n;i++)for(let j=0;j<n;j++){
        requireInput(A.cmp(abs(lower[i][j].exact),A.rat(1000000000000n))<=0&&(j<=i||eq(lower[i][j].exact,zero)),"InvalidProfile","original L coefficient and triangular domain");
        if(i===j)requireInput(A.cmp(lower[i][j].exact,zero)>0,"SingularTransform","strict positive diagonal");
      }
    }
    requireInput(typeof c.allow_exact_fallback==="boolean","Profile","explicit exact fallback permission");
    return {n,m,bound,source,lower,coordinates:p.coordinates};
  }
  function rne(x) {
    let q=x.n/x.d;if(x.n<0n&&x.n%x.d!==0n)q--;
    const remainder=x.n-q*x.d,twice=2n*remainder;
    return twice<x.d?q:twice>x.d?q+1n:(q%2n===0n?q:q+1n);
  }
  function grid(x,p,upper) {
    charge("grid_roundings");
    const D=1n<<BigInt(p),scaled=A.mul(x,A.rat(D));
    let q=scaled.n/scaled.d;if(scaled.n<0n&&scaled.n%scaled.d!==0n)q--;
    if(upper&&scaled.n%scaled.d!==0n)q++;
    return A.rat(q,D);
  }
  function legacyShadow(p) {
    const rows=[];
    for(const input of p.source){
      work.shadow_rows++;const out=new Array(p.n).fill(0),steps=[];
      if(p.coordinates==="OriginalIncrement")for(let j=0;j<p.n;j++)out[j]=input[j].number;
      else for(let j=p.n-1;j>=0;j--){
        work.shadow_components++;let tail=0;
        for(let i=j+1;i<p.n;i++)tail+=out[i]*p.lower[i][j].number;
        out[j]=(input[j].number-tail)/p.lower[j][j].number;
        steps.push({j,tail:Number.isFinite(tail)?numberWord(tail):null,value:Number.isFinite(out[j])?numberWord(out[j]):null});
        if(!Number.isFinite(out[j]))return {status:"NonFinite",rows,pending_row:{steps},association:"explicit left-to-right f64 reference"};
      }
      const words=out.map(numberWord),values=words.map(raw=>word(raw).exact);
      const inside=values.every(x=>A.cmp(abs(x),p.bound.exact)<=0);
      const raw=inside?values.map(x=>rne(A.mul(x,A.rat(Q))).toString()):null;
      const errors=raw?values.map((x,j)=>abs(A.sub(x,A.rat(BigInt(raw[j]),Q)))):null;
      rows.push({words,values:values.map(pack),q24_raw:raw,quantization_errors:errors?errors.map(pack):null,
        domain_pass:inside,steps});
    }
    return {status:rows.every(r=>r.domain_pass)?"legacy_domain_pass":"CoefficientBound",rows,association:"explicit left-to-right f64 reference; dimension-two witness is unambiguous"};
  }
  function residual(p,shadow) {
    if(p.coordinates==="OriginalIncrement"||shadow.status==="NonFinite")return null;
    const rows=[];
    for(let k=0;k<p.m;k++){
      work.residual_rows++;const z=shadow.rows[k].values.map(A.read),res=[],bounds=new Array(p.n);
      for(let j=0;j<p.n;j++){
        let sum=zero;for(let i=j;i<p.n;i++)sum=A.add(sum,A.mul(z[i],p.lower[i][j].exact));
        res.push(A.sub(p.source[k][j].exact,sum));
      }
      for(let j=p.n-1;j>=0;j--){
        let b=abs(res[j]);for(let i=j+1;i<p.n;i++)b=A.add(b,A.mul(abs(p.lower[i][j].exact),bounds[i]));
        bounds[j]=A.div(b,p.lower[j][j].exact);
      }
      const raw=shadow.rows[k].q24_raw;
      rows.push({residual:res.map(pack),absolute_solve_error_bound:bounds.map(pack),
        true_value_enclosure:z.map((x,j)=>packInterval([A.sub(x,bounds[j]),A.add(x,bounds[j])])),
        legacy_total_error_bound:raw?bounds.map((b,j)=>pack(A.add(b,abs(A.sub(z[j],A.rat(BigInt(raw[j]),Q)))))):null});
    }
    return rows;
  }
  function solveIntervals(p,precision) {
    work.interval_levels++;const rows=[];
    for(let k=0;k<p.m;k++){
      const z=new Array(p.n);pending={kind:"outward_triangular_solve",precision,row:k,completed:[]};
      for(let j=p.n-1;j>=0;j--){
        charge("component_steps");let lo=zero,hi=zero;
        for(let i=j+1;i<p.n;i++){
          const coefficient=p.lower[i][j].exact;
          const x=A.mul(coefficient,z[i][0]),y=A.mul(coefficient,z[i][1]);
          const pl=grid(A.min(x,y),precision,false),ph=grid(A.max(x,y),precision,true);
          lo=grid(A.add(lo,pl),precision,false);hi=grid(A.add(hi,ph),precision,true);
        }
        const nl=grid(A.sub(p.source[k][j].exact,hi),precision,false);
        const nh=grid(A.sub(p.source[k][j].exact,lo),precision,true);
        z[j]=[grid(A.div(nl,p.lower[j][j].exact),precision,false),grid(A.div(nh,p.lower[j][j].exact),precision,true)];
        pending.completed.push({j,interval:packInterval(z[j])});
      }
      rows.push(z);pending=null;
    }
    return rows;
  }
  function exactSolve(p) {
    const rows=[];
    for(let k=0;k<p.m;k++){
      work.exact_fallback_rows++;const z=new Array(p.n);pending={kind:"exact_triangular_fallback",row:k,completed:[]};
      for(let j=p.n-1;j>=0;j--){
        charge("component_steps");let tail=zero;
        for(let i=j+1;i<p.n;i++)tail=A.add(tail,A.mul(z[i],p.lower[i][j].exact));
        z[j]=A.div(A.sub(p.source[k][j].exact,tail),p.lower[j][j].exact);
        pending.completed.push({j,value:pack(z[j])});
      }
      rows.push(z.map(x=>[x,x]));pending=null;
    }
    return rows;
  }
  function classify(p,rows) {
    let outside=false,domainUnresolved=false,quantizationUnresolved=false;
    const details=rows.map(row=>row.map(v=>{
      const excluded=A.cmp(v[1],A.neg(p.bound.exact))<0||A.cmp(v[0],p.bound.exact)>0;
      const inside=A.cmp(v[0],A.neg(p.bound.exact))>=0&&A.cmp(v[1],p.bound.exact)<=0;
      const q=[rne(A.mul(v[0],A.rat(Q))),rne(A.mul(v[1],A.rat(Q)))];
      outside=outside||excluded;domainUnresolved=domainUnresolved||!inside;
      quantizationUnresolved=quantizationUnresolved||q[0]!==q[1];
      return {interval:packInterval(v),domain:excluded?"outside":inside?"inside":"unresolved",
        q24_endpoint_rounds:q.map(String),unique_q24:q[0]===q[1]?q[0].toString():null};
    }));
    const status=outside?"outside_original_domain":domainUnresolved?"domain_unresolved":quantizationUnresolved?"ambiguous_quantization":"certified";
    const raw=status==="certified"?details.map(row=>row.map(v=>v.unique_q24)):null;
    if(raw)raw.flat().forEach(s=>A.need(BigInt(s)>=-(1n<<53n)&&BigInt(s)<=(1n<<53n),"exact original Q24 magnitude bound"));
    return {status,details,q24_raw:raw};
  }
  function convert(c) {
    const result={name:c&&typeof c.name==="string"?c.name:null,status:"started",shadow:null,residual:null,levels:[],exact:null,
      original_point:null,selected_q24:null,first_error:null};
    let stage="admission";
    try {
      charge("cases");const p=admit(c);result.admitted={driver_dimension:p.n,utility_dimension:p.m,maximum_absolute_z:pack(p.bound.exact),coordinates:p.coordinates};
      stage="legacy shadow";result.shadow=legacyShadow(p);
      stage="exact residual";result.residual=residual(p,result.shadow);
      if(p.coordinates==="OriginalIncrement"){
        const rows=p.source.map(row=>row.map(x=>[x.exact,x.exact]));
        result.original_point={rows:rows.map(row=>row.map(packInterval)),decision:classify(p,rows)};
        result.status=result.original_point.decision.status;result.selected_q24=result.original_point.decision.q24_raw;return result;
      }
      for(const precision of limits.precisions){
        stage="outward p"+precision;const rows=solveIntervals(p,precision);
        const returned={precision,rows:rows.map(row=>row.map(packInterval)),decision:null};result.levels.push(returned);
        stage="classify p"+precision;returned.decision=classify(p,rows);
        if(returned.decision.status==="certified"||returned.decision.status==="outside_original_domain"){
          result.status=returned.decision.status;result.selected_q24=returned.decision.q24_raw;return result;
        }
      }
      if(c.allow_exact_fallback){
        stage="exact fallback";const rows=exactSolve(p);
        result.exact={rows:rows.map(row=>row.map(packInterval)),decision:null};
        stage="classify exact fallback";result.exact.decision=classify(p,rows);
        result.status=result.exact.decision.status;result.selected_q24=result.exact.decision.q24_raw;
      }else result.status=result.levels[result.levels.length-1].decision.status;
    }catch(error){
      result.status=error.classification==="invalid_input"?"invalid_input":
        /cap:|bit cap|work cap/.test(String(error.message))?"budget_exhausted":"internal_failure";
      result.first_error={stage,code:error.code??null,name:error.name,message:String(error.message)};
      result.failure_prefix={pending};if(work.first_error===null)work.first_error=Object.freeze({...result.first_error});
    }
    return result;
  }
  return {convert,snapshot:()=>Object.freeze({...work}),failurePrefix:()=>({pending}),limits};
}
return {createWhiteningEnvelope};
