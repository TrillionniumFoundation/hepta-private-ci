// FP64 causal token mixers. Rows are restarts, not continuations.
#include <algorithm>
#include <cmath>

namespace {
constexpr int D = 16, H = 8, T = 128;
enum Mix { HX, LEAK, FRONT, FRONT_LEAK, NO_CALL, NO_PANIC, TANH, ATTN };
inline double dot(const double* a, const double* b, int n=D) {
    double r = 0;
    for (int i=0; i<n; ++i) r += a[i]*b[i];
    return r;
}
inline void mv(const double* x, const double* w, double* z) {
    std::fill_n(z, D, 0.);
    for (int p=0; p<D; ++p)
        for (int q=0; q<D; ++q) z[q] += x[p]*w[p*D+q];
}
inline void projection_grad(const double* x, const double* w, const double* dz,
                            double* dx, double* dw) {
    for (int p=0; p<D; ++p) {
        dx[p] += dot(dz,w+p*D);
        for (int q=0; q<D; ++q) dw[p*D+q] += x[p]*dz[q];
    }
}

// Q,K each have 8 coordinates. V is the token embedding, unprojected.
// A fixed positional bias replaces additional learned position parameters.
void attention(const double* x, const double* w, double* y, const double* dy,
               double* dx, double* dw, bool back) {
    double qk[T][D], grad[T][D] = {};
    const double scale = 1/std::sqrt(double(H));
    for (int i=0; i<T; ++i) {
        mv(x+i*D,w,qk[i]);
        double a[T], g[T];
        for (int j=0; j<=i; ++j) a[j]=scale*dot(qk[i],qk[j]+H,H)-.25*(i-j);
        const double high=*std::max_element(a,a+i+1);
        double mass=0;
        for (int j=0; j<=i; ++j) mass+=(a[j]=std::exp(a[j]-high));
        if (!back) {
            std::fill_n(y+i*D,D,0.);
            for (int j=0; j<=i; ++j) {
                const double p = a[j]/mass;
                for (int k=0; k<D; ++k) y[i*D+k] += p*x[j*D+k];
            }
        } else {
            double center=0;
            for (int j=0; j<=i; ++j) {
                a[j]/=mass;
                g[j]=dot(dy+i*D,x+j*D);
                center += a[j]*g[j];
                for (int k=0; k<D; ++k) dx[j*D+k]+=a[j]*dy[i*D+k];
            }
            for (int j=0; j<=i; ++j) {
                const double r=scale*a[j]*(g[j]-center);
                for (int k=0; k<H; ++k) {
                    grad[i][k]+=r*qk[j][H+k];
                    grad[j][H+k]+=r*qk[i][k];
                }
            }
        }
    }
    if (back) for (int i=0; i<T; ++i)
        projection_grad(x+i*D,w,grad[i],dx+i*D,dw);
}
inline double value(const double* c, double u) {
    return ((c[0]*u+c[1])*u+c[2])*u+c[3];
}
inline double deriv(const double* c, double u) {
    return (3*c[0]*u+2*c[1])*u+c[2];
}
}

// Saved planes are contiguous vectors per token, ordered m, v, dCall, dRun.
// Causal readout filtering does not alter the feedback state.
extern "C" int mix(int kind, int n, bool back, const double* input, const double* w,
                   const double* table, double c0, double p0, double* output,
                   double* cache, const double* dout, double* din, double* dw,
                   double* crossings) {
    const bool front = kind==FRONT || kind==FRONT_LEAK;
    const bool leak = kind==LEAK || kind==FRONT_LEAK;
    const double call = (kind==NO_CALL || leak) ? 0 : .8;
    const double run = (kind==NO_PANIC || leak) ? 0 : .65;
    for (int row=0; row<n; ++row) {
        const int offset=row*T*D;
        const double* x=input+offset;
        double* y=output+offset;
        double* z=cache+4*offset;
        const double* grad=dout+offset;
        double* dx=din+offset;
        if (kind==ATTN) {
            attention(x,w,y,grad,dx,dw,back);
            continue;
        }
        if (!back) {
            double margin[D], adapt[D]={}, zero[D]={};
            std::fill_n(margin,D,.32);
            for (int t=0; t<T; ++t) {
                double* cell=z+t*4*D;
                const double* prev=t ? cell-4*D : zero;
                const double* prev2=t>1 ? cell-8*D : zero;
                double rec[D];
                mv(prev,w,rec);
                for (int q=0; q<D; ++q) {
                    const double v=std::tanh(x[t*D+q]+rec[q]);
                    cell[D+q]=v;
                    if (kind==TANH) {
                        y[t*D+q]=cell[q]=v;
                        continue;
                    }
                    const double s=margin[q];
                    if (!(s<=5 && std::isfinite(s))) return 1;
                    double c=0, r=0, dc=0, dr=0;
                    if (!leak) {
                        const double pos=std::max(0.,s);
                        const int index=std::min(int(1024*pos),5119);
                        const double* coeff=table+8*index;
                        const double u=pos-index/1024.;
                        c=call*(value(coeff,u)-c0);
                        r=run*(value(coeff+4,u)-p0);
                        if (s>0) {
                            dc=call*deriv(coeff,u);
                            dr=run*deriv(coeff+4,u);
                        }
                    }
                    cell[2*D+q]=dc;
                    cell[3*D+q]=dr;
                    margin[q]=s+.38*(-(s-.32)-c-r+adapt[q]+.45*v);
                    adapt[q]+=.152*(r-adapt[q]);
                    *crossings += s>0 && margin[q]<=0;
                    cell[q]=.35*prev[q]+2.6*(margin[q]-.32);
                    y[t*D+q]=front ? (cell[q]-.97*prev[q]+.217*prev2[q])/.4446 : cell[q];
                }
            }
        } else {
            double dm[D]={}, ds[D]={}, da[D]={};
            for (int t=T-1; t>=0; --t) {
                const double* cell=z+t*4*D;
                for (int q=0; q<D; ++q) {
                    const int i=t*D+q;
                    double d=grad[i];
                    if (front) {
                        if (t+1<T) d-=.97*grad[i+D];
                        if (t+2<T) d+=.217*grad[i+2*D];
                        d/=.4446;
                    }
                    dm[q]+=d;
                    const double v=cell[D+q];
                    if (kind==TANH) {
                        dx[i]=dm[q]*(1-v*v);
                        dm[q]=0;
                    } else {
                        const double dc=cell[2*D+q], dr=cell[3*D+q];
                        const double adj=ds[q]+2.6*dm[q];
                        dx[i]=adj*.38*.45*(1-v*v);
                        ds[q]=adj*(1-.38*(1+dc+dr))+.152*dr*da[q];
                        da[q]=.38*adj+.848*da[q];
                        dm[q]*=.35;
                    }
                }
                if (t) projection_grad(cell-4*D,w,dx+t*D,dm,dw);
            }
        }
    }
    return 0;
}

extern "C" void scatter(int n, const unsigned char* ids, const double* dx, double* de) {
    for (int i=0; i<n*T; ++i)
        for (int q=0; q<D; ++q) de[ids[i]*D+q]+=dx[i*D+q];
}
