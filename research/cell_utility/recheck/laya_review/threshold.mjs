// Independent threshold count. Integers below 2^50 are exact as JS Numbers.
// No logit data or model inputs.
function check(ok) { if (!ok) throw Error("threshold witness"); }
const N=2**23, T=2*N, B=12582915, A=[11184808,11184894];
const X=N*T, Y=N*(T+129), E=250;
check(Math.max(Math.abs(B*A[0]-X),Math.abs(B*A[1]-Y))===E);
let through=0, tied=0;
function fits(m,v) {
    // Width 2E/m < 1, so at most one integer lattice point is possible.
    let q=Math.ceil((v-E)/m);
    // At these magnitudes Number division is exact to <1e-8.
    // Correct at integer boundaries by exact products.
    if ((q-1)*m>=v-E) --q;
    if (q*m<v-E) ++q;
    check((q-1)*m<v-E && q*m>=v-E);
    if (q*m>v+E || (q>T && q%2)) return null;
    return Math.abs(q*m-v);
}
for (let m=N;m<T;m++) {
    const x=fits(m,X);
    if (x===null) continue;
    ++through;
    const y=fits(m,Y);
    if (y===null) continue;
    check(m===B && Math.max(x,y)===E);
    ++tied;
}
check(tied===1);
const report={first_coordinate_within:through,tied};
if (typeof console!=="undefined") console.log(JSON.stringify(report));
