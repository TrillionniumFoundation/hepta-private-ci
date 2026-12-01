// Single-threaded CPU forward and reverse of the autonomous cell, no framework state.
#include <cmath>
#include <vector>

template <typename T>
inline T bump(T v, T* derivative) {
    const T s = 2 * v;
    const T q = s * (1 - s);
    if (q <= 0) {
        *derivative = 0;
        return 0;
    }
    const T value = T(.2) * std::exp(T(4) - 1 / q);
    if (value == 0) { *derivative = 0; return 0; }
    *derivative = 2 * value * (1 - 2*s) / (q*q);
    return value;
}

template <typename T>
void forward_cell(const T* drive, T* out, T* mem, int batch, int time, int width, int mode) {
    const T a = std::exp(T(-.2)), u = 1-a, h = T(.5);
    for (int b=0; b<batch; ++b) {
        std::vector<T> trace(width, 0);
        for (int t=0; t<time; ++t) for (int j=0; j<width; ++j) {
            const int i = (b*time+t)*width+j;
            const T d=drive[i], old=t ? mem[i-width] : 0;
            const T free=a*old+u*d;
            if (mode==2) {
                const T hit=free>=h ? 1 : 0;
                mem[i]=free*(1-hit);
                trace[j]=a*trace[j]+hit;
                out[i]=trace[j];
            } else {
                trace[j]=a*trace[j]+2*u*d;
                if (mode==1) {mem[i]=0;out[i]=trace[j];continue;}
                const T v=free>=h ? d*(free-h)/(d-h) : free;
                mem[i]=v;
                T dv;
                out[i]=trace[j]+bump(v,&dv);
            }
        }
    }
}

template <typename T>
void backward_cell(const T* drive,const T* mem,const T* adj,T* grad,int batch,int time,int width,int mode) {
    const T a=std::exp(T(-.2)),u=1-a,h=T(.5);
    for (int b=0;b<batch;++b) {
        std::vector<T> gv(width,0),gt(width,0);
        for (int t=time-1;t>=0;--t) for(int j=0;j<width;++j) {
            const int i=(b*time+t)*width+j;
            const T d=drive[i],old=t ? mem[i-width] : 0, path=a*old+u*d;
            gt[j]+=adj[i];
            if(mode==2) {
                const T spike=path>=h ? 1 : 0;
                const T inv=1/(1+5*std::abs(path-h));
                const T ds=inv*inv;
                const T gf=gv[j]*(1-spike-path*ds)+gt[j]*ds;
                grad[i]=u*gf; gv[j]=a*gf;
            } else if(mode==1) {
                grad[i]=2*u*gt[j];
            } else {
                T dy; bump(mem[i],&dy);
                gv[j]+=adj[i]*dy;
                T dvd=a, ddd=u;
                if(path>=h) {
                    const T denom=d-h;
                    dvd=a*d/denom;
                    ddd=d*u/denom - h*(path-h)/(denom*denom);
                }
                grad[i]=2*u*gt[j]+gv[j]*ddd;
                gv[j]*=dvd;
            }
            gt[j]*=a;
        }
    }
}

extern "C" void cell_f32(const float* d,float* y,float* v,int b,int t,int w,int m){forward_cell(d,y,v,b,t,w,m);}
extern "C" void cell_f64(const double* d,double* y,double* v,int b,int t,int w,int m){forward_cell(d,y,v,b,t,w,m);}
extern "C" void vjp_f32(const float* d,const float* v,const float* g,float* out,int b,int t,int w,int m){backward_cell(d,v,g,out,b,t,w,m);}
extern "C" void vjp_f64(const double* d,const double* v,const double* g,double* out,int b,int t,int w,int m){backward_cell(d,v,g,out,b,t,w,m);}
