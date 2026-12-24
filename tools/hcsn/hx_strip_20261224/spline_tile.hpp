// Three consecutive knots per axis. Used inside adjoint.cpp by smooth_package.py.
struct Tile {
    Pair v, xu, tu;
    HX_INLINE Pair value() const { return v; }
    HX_INLINE Real dx(Real g, Real f) const { return 640*dot(xu,g,f); }
    HX_INLINE Real du(Real g, Real f) const { return 256*dot(tu,g,f); }
};
HX_INLINE Pair quad(Pair a, Pair b, Pair c, Real r) {
    Real left = Real(.5)-r, right = Real(.5)+r;
    Real p = Real(.5)*left*left, q = Real(.5)*right*right;
    return {b.s + p*(a.s-b.s) + q*(c.s-b.s),
            b.h + p*(a.h-b.h) + q*(c.h-b.h)};
}
HX_INLINE Pair deriv(Pair a, Pair b, Pair c, Real r) {
    return mix({b.s-a.s,b.h-a.h},{c.s-b.s,c.h-b.h},Real(.5)+r);
}
HX_INLINE Tile sample(const Pair* t, Real age, Real x) {
    Real a=age*256, b=(x-Real(.05))*640;
    if (!(a>=1 && a<767 && b>=1 && b<191)) {
        Pair bad={Real(nanf("")),Real(nanf(""))};
        return {bad,bad,bad};
    }
    int i=int(a+Real(.5)), j=int(b+Real(.5));
    const Pair *p=t+193*(i-1)+(j-1);
    Real y=a-i, r=b-j;
    Pair l=quad(p[0],p[1],p[2],r);
    Pair m=quad(p[193],p[194],p[195],r);
    Pair h=quad(p[386],p[387],p[388],r);
    Pair dl=deriv(p[0],p[1],p[2],r);
    Pair dm=deriv(p[193],p[194],p[195],r);
    Pair dh=deriv(p[386],p[387],p[388],r);
    return {quad(l,m,h,y),quad(dl,dm,dh,y),deriv(l,m,h,y)};
}
