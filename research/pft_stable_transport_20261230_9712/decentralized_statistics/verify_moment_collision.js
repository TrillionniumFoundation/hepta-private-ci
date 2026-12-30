"use strict";
// Exact witnesses: identical A/B/C, different constant-margin feasibility.
function verify() {
 const z=[[-3n,15n,18n],[23n,2n,5n]],lambda=[5n,1n,0n];
 const sums=z.map(a=>a.reduce((s,x)=>s+x,0n));
 const squares=z.map(a=>a.reduce((s,x)=>s+x*x,0n));
 const dualNormal=lambda.reduce((s,x,i)=>s+x*z[0][i],0n);
 const dualRhs=lambda.reduce((s,x)=>s+x,0n);
 const checks=[
 {id:"same_feature_moments",passed:sums.every(x=>x===30n)&&squares.every(x=>x===558n)},
 {id:"nonnegative_farkas_dual",passed:lambda.every(x=>x>=0n)&&dualNormal===0n&&dualRhs>0n},
 {id:"second_margin_system_feasible",passed:z[1].every(x=>x>=2n)},
 {id:"second_minimum_u_three_halves",passed:z[1].includes(2n)&&z[1].every(x=>x>=2n)},
 {id:"same_positive_equality_residual",passed:(3n*62n-100n)*31n===43n*62n}];
 return {schema:"hepta.moment_collision.exact.v1",checks,passed:checks.filter(x=>x.passed).length,total:checks.length,
 all_passed:checks.every(x=>x.passed),A:"62",B:"10",C:"3",equality_minimum_residual:"43/31",
 first_nonnegative_dual:["5","1","0"],second_feasible_u:"3/2",model_forwards:0,distributed_runs:0,
 scope:"Exact arithmetic witnesses; not a model or network experiment"};
}
if(typeof module!=="undefined")module.exports={verify};
