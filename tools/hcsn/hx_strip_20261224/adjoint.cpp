// Eight clocks, two bins of refractory mass. Each worker owns one trajectory.
#ifdef __CUDACC__
#define HX_INLINE __device__ __forceinline__
#define HX_KERNEL extern "C" __global__
#else
#include <cmath>
#define HX_INLINE inline
#define HX_KERNEL extern "C"
#endif

#ifdef HX_DOUBLE
using Real = double;
HX_INLINE Real squash(Real x) { return tanh(x); }
#else
using Real = float;
HX_INLINE Real squash(Real x) { return tanhf(x); }
#endif

struct Pair {
    Real s, h;
};

HX_INLINE Pair mix(Pair l, Pair r, Real t) {
    return {l.s + t*(r.s-l.s), l.h + t*(r.h-l.h)};
}
HX_INLINE Real dot(Pair p, Real g, Real f) {
    return p.h*g - p.s*f;
}

struct Tile {
    Pair a, b, c, d;
    Real tx, tu;

    HX_INLINE Pair value() const {
        return mix(mix(a,b,tx), mix(c,d,tx), tu);
    }
    HX_INLINE Real dx(Real g, Real f) const {
        Pair p = mix(a,c,tu), q = mix(b,d,tu);
        return Real(640)*((q.h-p.h)*g - (q.s-p.s)*f);
    }
    HX_INLINE Real du(Real g, Real f) const {
        Pair p = mix(a,b,tx), q = mix(c,d,tx);
        return Real(256)*((q.h-p.h)*g - (q.s-p.s)*f);
    }
};

HX_INLINE Tile sample(const Pair *table, Real age, Real x) {
    Real v = age*Real(256);
    Real u = (x-Real(0.05))*Real(640);
    // The finite-input recurrences give interior coordinates. Also guard
    // non-finite inputs before converting to integers or accessing a table.
    if (!(v >= 0 && v < 768 && u >= 0 && u < 192)) {
        Pair bad = {Real(nanf("")), Real(nanf(""))};
        return {bad,bad,bad,bad,0,0};
    }
    int i = int(v), j = int(u);
    const Pair *p = table + 193*i+j;
    return {p[0],p[1],p[193],p[194],u-j,v-i};
}

template<bool reverse>
HX_INLINE void run(const Real *input, const Pair *table, const Real *cot,
                   Real *output, int stride, int base, Real anchor) {
    Real b[8], j[8], theta[8], v[8], z[8];
    // Birth s=0 has unit mass. Later cohorts with s<3 have zero mass.
    #pragma unroll
    for (int t=0; t<8; ++t) {
        Real prev = t ? b[t-1] : 0;
        v[t] = squash(input[base+t*stride]+4*prev);
        theta[t] = (t ? theta[t-1] : 0) + Real(0.1)*(1+Real(0.7)*v[t]);
        Real active = 0, h = 0;
        #pragma unroll
        for (int s=0; s<=t; ++s) {
            if (s==1 || s==2) continue;
            Real w = s ? j[s-3] : 1;
            Real age = theta[t] - (s ? theta[s-1] : 0);
            Real x = Real(0.2) - (s ? b[s-1] : 0);
            Pair p = sample(table,age,x).value();
            active += w*p.s;
            h += w*p.h;
        }
        j[t] = 1-active - (t ? j[t-1] : 0) - (t>1 ? j[t-2] : 0);
        z[t] = squash(h+anchor);
        b[t] = Real(0.35)*prev + Real(0.08775)*z[t];
        if (!reverse) output[base+t*stride] = b[t];
    }
    if (!reverse) return;
    Real db[8]={}, dt[8]={}, dj[8]={};
    #pragma unroll
    for (int t=7; t>=0; --t) {
        Real r = db[t]+cot[base+t*stride];
        Real g = r*Real(0.08775)*(1-z[t]*z[t]);
        Real f = dj[t];
        if (t) dj[t-1] -= f;
        if (t>1) dj[t-2] -= f;
        #pragma unroll
        for (int s=0; s<=t; ++s) {
            if (s==1 || s==2) continue;
            Real w = s ? j[s-3] : 1;
            Real age = theta[t] - (s ? theta[s-1] : 0);
            Real x = Real(0.2) - (s ? b[s-1] : 0);
            Tile tile = sample(table,age,x);
            Real rate = w*tile.du(g,f);
            dt[t] += rate;
            if (s) {
                dj[s-3] += dot(tile.value(),g,f);
                db[s-1] -= w*tile.dx(g,f);
                dt[s-1] -= rate;
            }
        }
        Real d = Real(0.07)*(1-v[t]*v[t])*dt[t];
        output[base+t*stride] = d;
        if (t) {
            db[t-1] += Real(0.35)*r + 4*d;
            dt[t-1] += dt[t];
        }
    }
}

HX_KERNEL void hx(const Real *input, const Pair *table, const Real *cot,
                  Real *output, int n, int width, Real anchor) {
#ifdef __CUDACC__
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i<n) {
#else
    for (int i=0; i<n; ++i) {
#endif
        int base = 8*width*(i/width)+i%width;
        if (cot) run<true>(input,table,cot,output,width,base,anchor);
        else run<false>(input,table,cot,output,width,base,anchor);
    }
}
