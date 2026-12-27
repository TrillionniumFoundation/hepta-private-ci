"use strict";
// Exact finite input-matrix computations used in the V8 research run.
// No host, network, model, fitting, or policy-value invocation.
const modularRowRank = function(rawRows){
 const prime=65521;for(let d=2;d*d<=prime;d++)if(prime%d===0)throw Error("rank modulus is not prime");
 const a=rawRows.map(r=>r.map(x=>((x%prime)+prime)%prime));if(a.some(r=>r.length!==a[0].length))throw Error("rectangular matrix");let rank=0,det=1;const columns=[],rowPermutation=a.map((_,i)=>i),swaps=[];
 function pow(b,e){let v=1;while(e){if(e%2)v=(v*b)%prime;b=(b*b)%prime;e=Math.floor(e/2);}return v;}
 for(let j=0;j<a[0].length&&rank<a.length;j++){let k=rank;while(k<a.length&&a[k][j]===0)k++;if(k===a.length)continue;if(k!==rank){[a[k],a[rank]]=[a[rank],a[k]];[rowPermutation[k],rowPermutation[rank]]=[rowPermutation[rank],rowPermutation[k]];swaps.push([rank,k]);det=(prime-det)%prime;}const pivot=a[rank][j];det=det*pivot%prime;const inv=pow(pivot,prime-2);if(pivot*inv%prime!==1)throw Error("inverse");for(let t=j;t<a[0].length;t++)a[rank][t]=a[rank][t]*inv%prime;for(let i=rank+1;i<a.length;i++){const factor=a[i][j];for(let t=j;t<a[0].length;t++)a[i][t]=(a[i][t]-factor*a[rank][t]%prime+prime)%prime;}columns.push(j);rank++;}
 return{modulus:prime,rows:a.length,cols:a[0].length,rank,full_row_rank:rank===a.length,pivot_columns:columns,pivot_rows:rowPermutation.slice(0,rank),selected_minor_determinant_mod_p:det,swaps:swaps.length,arithmetic:"integer products <65521^2 <2^53; every operation exact in V8 Number",conclusion:rank===a.length?"full row rank over rational numbers":"modular lower bound only; rank over rationals may be larger"};
};
const squareBareissDeterminant = function(rows,columns){
 const a=rows.map(row=>columns.map(j=>BigInt(row[j]))),n=a.length;if(columns.length!==n)throw Error("square minor");let prev=1n,sign=1n,maxBits=0,divisions=0;
 for(let k=0;k<n-1;k++){let r=k;while(r<n&&a[r][k]===0n)r++;if(r===n)return{determinant:"0",nonzero:false};if(r!==k){[a[r],a[k]]=[a[k],a[r]];sign=-sign;}const pivot=a[k][k];for(let i=k+1;i<n;i++){for(let j=k+1;j<n;j++){const num=a[i][j]*pivot-a[i][k]*a[k][j];if(num%prev!==0n)throw Error("nonexact Bareiss division");a[i][j]=num/prev;const b=(a[i][j]<0n?-a[i][j]:a[i][j]).toString(2).length;maxBits=Math.max(maxBits,b);if(b>8192)throw Error("integer cap");divisions++;}a[i][k]=0n;}prev=pivot;}
 const det=sign*a[n-1][n-1];return{determinant:det.toString(),nonzero:det!==0n,mod65521:Number((det%65521n+65521n)%65521n),maximum_integer_bits:maxBits,exact_divisions:divisions,arithmetic:"fraction-free BigInt Bareiss; every division exact"};
};
const incidenceBareissRank = function(raw){const m=raw.length,n=raw[0].length;if(m>240||n>101)throw Error("declared finite incidence cap");const a=raw.map(r=>r.map(x=>{if(!Number.isInteger(x))throw Error("integer matrix");return BigInt(x);})),order=a.map((_,i)=>i);let rank=0,prev=1n,swaps=0,divisions=0,maxBits=0;const cols=[];
for(let col=0;col<n&&rank<m;col++){let row=rank;while(row<m&&a[row][col]===0n)row++;if(row===m)continue;if(row!==rank){[a[row],a[rank]]=[a[rank],a[row]];[order[row],order[rank]]=[order[rank],order[row]];swaps++;}const pivot=a[rank][col];for(let i=rank+1;i<m;i++){const left=a[i][col];for(let j=col+1;j<n;j++){const num=a[i][j]*pivot-left*a[rank][j];if(num%prev!==0n)throw Error("nonexact division");const value=num/prev;a[i][j]=value;const bits=(value<0n?-value:value).toString(2).length;maxBits=Math.max(maxBits,bits);if(bits>2048)throw Error("integer cap");divisions++;}a[i][col]=0n;}prev=pivot;cols.push(col);rank++;}
const trailing=a.slice(rank).every(r=>r.every(x=>x===0n));if(!trailing)throw Error("uneliminated trailing row");return{rows:m,cols:n,exact_rank:rank,pivot_columns:cols,pivot_rows:order.slice(0,rank),pivot_minor_determinant:(swaps%2?-prev:prev).toString(),all_trailing_rows_zero:trailing,max_bits:maxBits,exact_divisions:divisions,method:"rectangular fraction-free BigInt Bareiss elimination with checked exact division and full zero residual"};};
function checkPublicRows(capsule, graph) {
  if (capsule.Q !== 16777216 || capsule.choice_bindings.length !== 240) throw Error("frozen finite domain");
  for (const row of capsule.choice_bindings) {
    const n = graph.nodes[row.gid];
    if (!n || n.kind !== "choice" || n.program !== "queried") throw Error("original queried choice");
    for (const [side, start, end] of [["left", 0, 384], ["right", 384, 768], ["controls", 768, 800]]) {
      const values = capsule.packet_sets[side][row[side]].values;
      if (values.length !== end-start || values.some((v, i) => !Number.isInteger(v) || Math.abs(v)>16777216 || v!==n.query_input_q24[start+i])) throw Error("whole original public packet");
    }
  }
  return true;
}
function verifyArithmetic(capsule) {
  const answers = {};
  for (const [side, key] of [["left", "all_left"], ["right", "all_right"], ["controls", "controls"]]) {
    const rows = capsule.packet_sets[side].map(x => x.values);
    const modular = modularRowRank(rows);
    const exact = squareBareissDeterminant(rows, modular.pivot_columns);
    if (!modular.full_row_rank || !exact.nonzero || exact.determinant !== capsule.exact_determinants[key].determinant || exact.mod65521 !== modular.selected_minor_determinant_mod_p) throw Error("independent determinant identity");
    answers[side] = {rows: rows.length, determinant: exact.determinant};
  }
  const B = capsule.choice_bindings.map(row => {
    const v = Array(101).fill(0); v[row.left]=1; v[48+row.right]=1; v[96+row.controls]=1; return v;
  });
  const exact = incidenceBareissRank(B), modular = modularRowRank(B);
  if (exact.exact_rank!==90 || modular.rank!==90 || !exact.all_trailing_rows_zero || exact.pivot_minor_determinant!=="1") throw Error("complete incidence rank identity");
  return {answers, incidence: exact, native_preclip_dimension_per_column: 90, native_feasibility_claimed: false};
}
if (typeof module !== "undefined") module.exports = {modularRowRank, squareBareissDeterminant, incidenceBareissRank, checkPublicRows, verifyArithmetic};
