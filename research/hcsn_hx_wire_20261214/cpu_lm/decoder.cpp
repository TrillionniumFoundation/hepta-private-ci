// Receiver sees only transmitted m; the forward pass has no sender tape.
#include <algorithm>
#include <cmath>
namespace {
constexpr int D=16, T=128;
inline double value(const double* c, double x) {
    return ((c[0]*x+c[1])*x+c[2])*x+c[3];
}
inline double slope(const double* c, double x) {
    return (3*c[0]*x+2*c[1])*x+c[2];
}
}

// Saved slopes are calculated from the boundary by the receiving process.
extern "C" int decode(int n, const double* m, const double* table,
                      double c0, double p0, double* v, double* deriv) {
    for (int r=0; r<n; ++r) {
        double last[D]={}, adapt[D]={};
        for (int t=0; t<T; ++t) for (int q=0; q<D; ++q) {
            const int i=(r*T+t)*D+q;
            const double s=(m[i]-.35*(t ? m[i-D] : 0.))/2.6;
            const double margin=.32+last[q];
            if (!(margin<=5 && std::isfinite(margin))) return 1;
            const double x=std::max(0.,margin);
            const int index=std::min(int(x*1024),5119);
            const double* coeff=table+8*index;
            const double u=x-index/1024.;
            const double c=.8*(value(coeff,u)-c0);
            const double run=.65*(value(coeff+4,u)-p0);
            v[i]=(s-.62*last[q]+.38*(c+run-adapt[q]))/.171;
            last[q]=s;
            adapt[q]+=.152*(run-adapt[q]);
            deriv[2*i]=margin>0 ? .8*slope(coeff,u) : 0;
            deriv[2*i+1]=margin>0 ? .65*slope(coeff+4,u) : 0;
        }
    }
    return 0;
}

extern "C" void pullback(int n, const double* dz, const double* deriv, double* dm) {
    for (int r=0; r<n; ++r) {
        double ds[D]={}, da[D]={}, future[D]={};
        for (int t=T-1; t>=0; --t) for (int q=0; q<D; ++q) {
            const int i=(r*T+t)*D+q;
            const double g=dz[i]/.171, dc=deriv[2*i], dr=deriv[2*i+1];
            const double adj=g+ds[q];
            dm[i]=(adj-.35*future[q])/2.6;
            future[q]=adj;
            ds[q]=(-.62+.38*(dc+dr))*g+.152*dr*da[q];
            da[q]=.848*da[q]-.38*g;
        }
    }
}
