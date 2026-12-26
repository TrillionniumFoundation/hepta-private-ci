function hcsnGlobalRawBound() {
  const phi = t => Math.exp(-t*t/2) / Math.sqrt(2*Math.PI);
  const c0 = phi(0), c1 = phi(1);
  const r1 = [Math.sqrt(2-Math.sqrt(3)), Math.sqrt(2+Math.sqrt(3))];
  const r3 = [Math.sqrt(3-Math.sqrt(6)), Math.sqrt(3+Math.sqrt(6))];
  const h1 = Math.max(...r1.map(t => Math.abs(t*(1-t*t)*phi(t))));
  const h3 = Math.max(...r3.map(t => Math.abs(t*(3-t*t)*phi(t))));
  const sigmaMin = 0.45, T = 0.5, durationMin = 0.15;
  const xMax = 0.35, kappaMax = 1.5;
  const U = [
    [2*kappaMax*xMax, 0, 0, xMax*xMax],
    [4*c0/(sigmaMin*Math.sqrt(T)), 4*c1/sigmaMin, 0, 0],
    [2*c0/sigmaMin*(1/Math.sqrt(T)+1/Math.sqrt(durationMin)),
     4*c1/sigmaMin, c1/durationMin, 0],
    [c0/sigmaMin*(Math.pow(T,-1.5)+Math.pow(durationMin,-1.5)),
     h1/sigmaMin*(1/T+1/durationMin), h3/(2*durationMin*durationMin), 0]
  ];
  const widths = [0.27, 0.30, 0.09, 1.20];
  const scaled = U.map(row => row.map((value,j) => value*widths[j]/4));
  const rawBound = Math.sqrt(scaled.flat().reduce((sum,x) => sum+x*x,0));
  return { c0, c1, h1, h3, U, scaled,
    rawFrobeniusBound: rawBound, threeClassLogitBound: 20*rawBound };
}
const result = hcsnGlobalRawBound();
// Print JSON.stringify(result, null, 2) in a standard JavaScript environment.
