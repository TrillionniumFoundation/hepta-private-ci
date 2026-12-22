function rationalTools(){
 const abs=x=>x<0n?-x:x;
 function gcd(a,b){a=abs(a);b=abs(b);while(b){let z=a%b;a=b;b=z;}return a;}
 function F(a,b=1n){a=BigInt(a);b=BigInt(b);if(b<0n){a=-a;b=-b;}if(!b)throw Error("zero denominator");let g=gcd(a,b);return[a/g,b/g];}
 const add=(a,b)=>F(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);
 const sub=(a,b)=>F(a[0]*b[1]-b[0]*a[1],a[1]*b[1]);
 const mul=(a,b)=>F(a[0]*b[0],a[1]*b[1]);
 const div=(a,b)=>F(a[0]*b[1],a[1]*b[0]);
 const square=a=>mul(a,a);
 const eq=(a,b)=>a[0]*b[1]===b[0]*a[1];
 const le=(a,b)=>a[0]*b[1]<=b[0]*a[1];
 const sum=xs=>xs.reduce(add,F(0));
 const pair=x=>x.map(String),value=x=>Number(x[0])/Number(x[1]);
 function words(hex){
  if(typeof hex!=="string"||hex.length%8||!/^[0-9a-f]+$/.test(hex))throw Error("whole F32 hex");
  const bytes=Uint8Array.from(hex.match(/../g).map(x=>parseInt(x,16))),dv=new DataView(bytes.buffer);
  const vals=[],exact=[];
  for(let i=0;i<bytes.length;i+=4){
   const word=dv.getUint32(i,true),v=dv.getFloat32(i,true),exponent=(word>>>23)&255;
   if(!Number.isFinite(v))throw Error("nonfinite F32");
   let m=BigInt(word&8388607),power=exponent===0?-149:exponent-127-23;
   if(exponent!==0)m+=1n<<23n;if(word>>>31)m=-m;
   exact.push(power<0?F(m,1n<<BigInt(-power)):F(m<<BigInt(power)));vals.push(v);
  }
  return{vals,exact};
 }
 return{F,add,sub,mul,div,square,eq,le,sum,pair,value,words};
}

function rankActualHeadFeatures(material){
 const {F,mul,pair}=rationalTools();let checks=0;const check=(v,m)=>{checks++;if(!v)throw Error(m);};
 function hex(s){const m=/^([+-]?)0x([0-9a-f]+)\.([0-9a-f]+)p([+-]?\d+)$/.exec(s);check(!!m,"exact hexadecimal feature");let n=BigInt("0x"+m[2]+m[3]);if(m[1]==="-")n=-n;const e=Number(m[4])-4*m[3].length;return e>=0?F(n<<BigInt(e)):F(n,1n<<BigInt(-e));}
 const data=material.actual_feature_report.features;check(data.length===152,"all actual feature rows");
 const X=data.map(r=>{check(r.features_f64.length===17,"one actual shared video row 16 weights plus bias");const x=r.features_f64.map(hex);check(x[16][0]===1n&&x[16][1]===1n,"bias feature");return x;});
 const P=65537n;for(let d=2n;d*d<=P;d++)check(P%d!==0n,"verified prime modulus");
 const mod=x=>(x%P+P)%P;
 function pow(a,n){let v=1n;for(;n;n>>=1n,a=mod(a*a))if(n&1n)v=mod(v*a);return v;}
 function inv(a){check(a!==0n,"nonzero prime pivot");const v=pow(a,P-2n);check(mod(a*v)===1n,"modular inverse");return v;}
 const XM=X.map(row=>row.map(x=>mod(x[0]*inv(mod(x[1])))));
 function cert(indices){
  const A=indices.map(i=>XM[i].slice()),labels=indices.slice(),pivots=[];let row=0,det=1n,swaps=0;
  for(let col=0;col<17&&row<A.length;col++){let k=row;while(k<A.length&&A[k][col]===0n)k++;if(k===A.length)continue;
   if(k!==row){[A[k],A[row]]=[A[row],A[k]];[labels[k],labels[row]]=[labels[row],labels[k]];swaps++;}
   const v=A[row][col],vi=inv(v);det=mod(det*v);pivots.push({row:labels[row],context:data[labels[row]].context,payload_id:data[labels[row]].payload_id,column:col,pivot:String(v)});
   for(let j=col;j<17;j++)A[row][j]=mod(A[row][j]*vi);
   for(let k=row+1;k<A.length;k++){const q=A[k][col];if(q!==0n)for(let j=col;j<17;j++)A[k][j]=mod(A[k][j]-q*A[row][j]);}
   row++;
  }
  const minorIndices=pivots.map(x=>x.row),B=minorIndices.map(i=>XM[i].slice());let minorDet=1n,minorSwaps=0;
  check(row===17,"full shared-row rank");
  for(let j=0;j<17;j++){let k=j;while(k<17&&B[k][j]===0n)k++;check(k<17,"actual nonzero square minor");
   if(k!==j){[B[k],B[j]]=[B[j],B[k]];minorSwaps++;}
   const v=B[j][j];minorDet=mod(minorDet*v);const vi=inv(v);
   for(let k=j+1;k<17;k++){const q=mod(B[k][j]*vi);for(let z=j;z<17;z++)B[k][z]=mod(B[k][z]-q*B[j][z]);}
  }
  if(minorSwaps%2)minorDet=mod(-minorDet);check(minorDet!==0n,"exact rank 17 certificate");
  return {rows:indices.length,columns:17,rank_over_rationals:17,prime_modulus:String(P),minor_rows:minorIndices,minor_row_identities:minorIndices.map(i=>({row:i,context:data[i].context,payload_id:data[i].payload_id})),minor_determinant_mod_prime:String(minorDet),pivot_trace:pivots,full_row_nonzero_minor_certified:true};
 }
 const aliases=new Map();X.forEach((r,i)=>{const k=r.map(x=>pair(x).join("/")).join(",");if(!aliases.has(k))aliases.set(k,[]);aliases.get(k).push(i);});
 const all=Array.from({length:152},(_,i)=>i),early=all.filter(i=>data[i].early),terminal=all.filter(i=>!data[i].early);
 check(early.length===24&&terminal.length===128,"original early/terminal partition");
 const earlyCertificate=cert(early),terminalCertificate=cert(terminal),allCertificate=cert(all);
 return {schema:"hepta-n11-actual-video-feature-exact-rank-v1",checks,actual_feature_rows:152,unique_exact_feature_rows:aliases.size,nontrivial_alias_groups:[...aliases.values()].filter(x=>x.length>1),early:earlyCertificate,terminal:terminalCertificate,all:allCertificate,
  implications:["For one shared video output coordinate with fixed actual head arguments, preserving all 24 early real preactivations exactly forces its 17-parameter update to zero.","This is not a proof that preserving early encoded bytes forces a zero update: those byte equalities define finite quantization slabs, and N7 already passed a nonzero head-bias update.","The actual 128 terminal real preactivation changes are coupled through a rank-17 feature map per shared output coordinate; they cannot be chosen as 128 independent controls.","No statement is made about uniform F32 kernel error, future feature changes, finite native codec feasibility, or a new generator candidate."],new_model_calls:0,new_optimization:0};
}
return rankActualHeadFeatures;