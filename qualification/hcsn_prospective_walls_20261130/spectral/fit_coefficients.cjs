// Fit a numerical polynomial to the finite-maturity He–Xiong shape response.
const {finiteResponse}=require("../stopping/prospective_wall.js");
const n=96, maxRate=4, nodes=Array.from({length:n},(_,j)=>Math.PI*(j+.5)/n);
const values=nodes.map(theta=>finiteResponse(maxRate*(1+Math.cos(theta))/4,4096).assetGain);
function cosineCoefficients(y) {
  return y.map((_,k)=>y.reduce((s,v,j)=>s+v*Math.cos(k*nodes[j]),0)*(k===0?1:2)/n);
}
console.log(JSON.stringify({maxRate,degree:n-1,forward:cosineCoefficients(values),
                            inverse:cosineCoefficients(values.map(v=>1/v))},null,2));
