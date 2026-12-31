function verifyGeluBound(){
  let previous=[1n,0n], current=[1n,1n];
  const moments=[{n:0,a:"1",b:"0"},{n:1,a:"1",b:"1"}];
  for(let n=1n;n<=5n;n++){
    const next=[n*previous[0]+2n*current[1],n*previous[1]+current[0]];
    previous=current; current=next;
    moments.push({n:Number(n+1n),a:next[0].toString(),b:next[1].toString()});
  }
  if(current[0]!==173n||current[1]!==65n) throw Error("MOMENT_RECURRENCE");
  const piMargin=8n*281476n-25n*89625n;
  const finalMargin=1957n**2n*25n*2249n**2n-10800n**2n*720n**2n*8n;
  if(piMargin<=0n||finalMargin<=0n) throw Error("STRICT_RATIONAL_BOUND");
  return {schema:"pft.gelu-global-lipschitz-exact-arithmetic.v1",passed:true,lipschitz_upper:"113/100",
    moments,e_lower:"1957/720",pi_lower:"25/8",machin_lower:"281476/89625",
    pi_cross_product_margin:piMargin.toString(),final_cross_product_margin:finalMargin.toString(),
    floating_point_math_calls:0,model_calls:0,native_hia_calls:0,
    scope:"Exact arithmetic support for the accompanying analytic proof; not an FP32 GELU implementation error bound."};
}
console.log(JSON.stringify(verifyGeluBound(), null, 2));
