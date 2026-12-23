// Read the retained v3 Core/assembly as input; no HIA execution is performed.
export function revise(core){
  const p=structuredClone(core);
  const ops=p.functions[0].blocks[0].ops;
  const a=ops.filter(o=>o.out?.[0]?.name==="maxmass");
  const b=ops.filter(o=>o.out?.[0]?.name==="bounded");
  if(a.length!==1||b.length!==1||a[0].op!=="const"||a[0].attrs.value!==4294967280||b[0].op!=="compare.le"||b[0].args.join(",")!=="mass,maxmass")throw Error("Unexpected exact parent");
  a[0].attrs.value=4294967281;b[0].op="compare.lt";
  return p;
}
