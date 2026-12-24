// Tensor-product B-spline over S, h0 and the three shared contract directions.
struct Tile {
    Pair v, xu, tu;
    Real dc[3];
    HX_INLINE Pair value() const { return v; }
    HX_INLINE Real dx(Real g, Real f) const { return 640*dot(xu,g,f); }
    HX_INLINE Real du(Real g, Real f) const { return 256*dot(tu,g,f); }
};
HX_INLINE Real quad(Real a, Real b, Real c, Real r) {
    Real l=Real(.5)-r,h=Real(.5)+r;
    return b+Real(.5)*l*l*(a-b)+Real(.5)*h*h*(c-b);
}
HX_INLINE Real deriv(Real a, Real b, Real c, Real r) {
    Real d=b-a;
    return d+(Real(.5)+r)*((c-b)-d);
}
HX_INLINE Tile sample(const Real* t, Real age, Real x, const Real* coeff) {
    Real a=age*256, b=(x-Real(.05))*640;
    if (!(a>=1 && a<767 && b>=1 && b<191)) {
        Pair bad={Real(nanf("")),Real(nanf(""))};
        return {bad,bad,bad,{bad.h,bad.h,bad.h}};
    }
    int i=int(a+Real(.5)),j=int(b+Real(.5));
    Real y=a-i,r=b-j;
    const Real *base=t+5*(193*(i-1)+(j-1));
    Real val[5],xu[5],tu[5];
    #pragma unroll
    for (int k=0;k<5;++k) {
        Real tmp[3],dt[3];
        #pragma unroll
        for (int row=0;row<3;++row) {
            const Real* p=base+row*965+k;
            tmp[row]=quad(p[0],p[5],p[10],r);
            dt[row]=deriv(p[0],p[5],p[10],r);
        }
        val[k]=quad(tmp[0],tmp[1],tmp[2],y);
        xu[k]=quad(dt[0],dt[1],dt[2],y);
        tu[k]=deriv(tmp[0],tmp[1],tmp[2],y);
    }
    #pragma unroll
    for (int k=0;k<3;++k) {
        val[1]+=coeff[k]*val[k+2];
        xu[1]+=coeff[k]*xu[k+2];
        tu[1]+=coeff[k]*tu[k+2];
    }
    return {{val[0],val[1]},{xu[0],xu[1]},{tu[0],tu[1]},{val[2],val[3],val[4]}};
}
