// Same transmitter, causal feedback equalizer on the received log boundary.
#include <algorithm>
#include <cmath>

namespace {
constexpr int D=16, T=128;
inline double value(const double* a,double x) {
    return ((a[0]*x+a[1])*x+a[2])*x+a[3];
}
inline double deriv(const double* a,double x) {
    return (3*a[0]*x+2*a[1])*x+a[2];
}
}

extern "C" int send(int n,const double* x,const double* w,const double* table,
                    double c0,double p0,double lag,double eta,
                    double* wire,double* key,double* tape,double* crossed) {
    for (int row=0; row<n; ++row) {
        double s[D]={},a[D]={},sr[D]={},ar[D]={},m[D]={};
        for (int t=0;t<T;++t) {
            const int first=(row*T+t)*D;
            double rec[D]={};
            if (t) for (int p=0;p<D;++p)
                for (int q=0;q<D;++q) rec[q]+=key[first-D+p]*w[p*D+q];
            for (int q=0;q<D;++q) {
                const int i=first+q;
                const double v=std::tanh(x[i]+rec[q]);
                const double margin=.32+s[q];
                if (!(margin<=5. && std::isfinite(margin))) return 1;
                const double z=std::max(margin,0.);
                const int index=std::min(int(z*1024),5119);
                const double* cell=table+8*index;
                const double u=z-index/1024.;
                const double c=.8*(value(cell,u)-c0);
                const double r=.65*(value(cell+4,u)-p0);
                const double next=.62*s[q]+.171*v-.38*(c+r-a[q]);
                *crossed+=margin>0. && .32+next<=0.;
                s[q]=next;
                a[q]=.848*a[q]+.152*r;
                const double msg=.35*m[q]+2.6*next;
                wire[i]=msg;
                // The receiver uses only m, m_prev, its own sr and ar.
                const double decoded=(msg-.35*m[q])/2.6;
                key[i]=(decoded-lag*sr[q]-.38*ar[q])/.171;
                ar[q]=.848*ar[q]+eta*sr[q];
                sr[q]=decoded;
                m[q]=msg;
                tape[3*i]=v;
                tape[3*i+1]=margin>0?.8*deriv(cell,u):0.;
                tape[3*i+2]=margin>0?.65*deriv(cell+4,u):0.;
            }
        }
    }
    return 0;
}

extern "C" void pull(int n,const double* w,const double* tape,
                     const double* key,const double* external,double lag,double eta,
                     double* dx,double* dw) {
    for (int row=0;row<n;++row) {
        double s[D]={},a[D]={},sr[D]={},ar[D]={},m[D]={},k[D]={};
        for (int t=T-1;t>=0;--t) {
            const int first=(row*T+t)*D;
            for (int q=0;q<D;++q) {
                const int i=first+q;
                const double v=tape[3*i],dc=tape[3*i+1],dr=tape[3*i+2];
                const double u=k[q]/.171;
                const double rec=sr[q]+u;
                sr[q]=-lag*u+eta*ar[q];
                ar[q]=-.38*u+.848*ar[q];
                const double message=external[i]+m[q]+rec/2.6;
                m[q]=.35*(message-rec/2.6);
                const double adj=s[q]+2.6*message;
                dx[i]=.171*adj*(1-v*v);
                s[q]=adj*(.62-.38*(dc+dr))+.152*dr*a[q];
                a[q]=.38*adj+.848*a[q];
            }
            if (t) for (int p=0;p<D;++p) {
                double z=0.;
                for (int q=0;q<D;++q) {
                    z+=w[p*D+q]*dx[first+q];
                    dw[p*D+q]+=key[first-D+p]*dx[first+q];
                }
                k[p]=z;
            }
        }
    }
}
