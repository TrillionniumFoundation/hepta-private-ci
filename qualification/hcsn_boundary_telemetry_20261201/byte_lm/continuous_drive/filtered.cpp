// Fused CPU event integration and exact transverse implicit derivatives for tau=0.1.
#include <algorithm>
#include <cmath>
#include <limits>
#include <vector>

inline double power9(double s) {
    const double ss=s*s, s4=ss*ss;
    return s4*s4*s;
}
inline double coef_d(double s) {return (s-s*power9(s))/9.0;}
inline double flow(double s,double v,double d,double g) {
    const double k=coef_d(s); return s*v+k*d+(1.0-s-k)*g;
}
inline double target_drive(double s,double d,double g){return g+(d-g)*s*power9(s);}

template<class T> void filt(const T* target,T* output,T* local,double* stats,int B,int N,int D) {
    const double h=.5,a=std::exp(-.2),b=std::exp(-2.),kd=coef_d(a),kg=1-a-kd;
    int events=0;double min_rate=std::numeric_limits<double>::infinity();
    for(int n=0;n<B;++n){
        std::vector<double> vv(D,0),dd(D,1),ww(D,0);
        for(int t=0;t<N;++t)for(int j=0;j<D;++j){
            const int i=(n*N+t)*D+j;
            const double old=vv[j],d=dd[j],g=target[i],end=flow(a,old,d,g);
            const double dend=b*d+(1-b)*g;
            double s_peak=a, top=end;
            if(d>old && dend<end){
                const double c1=old-g+(d-g)/9., c10=-(d-g)/9.;
                const double ratio=-c1/(10*c10);
                if(ratio>0){
                    s_peak=std::clamp(std::pow(ratio,1./9),a,1.);
                    top=flow(s_peak,old,d,g);
                }
            }
            double v=end,dv=a,dd0=kd,dg=kg;
            if(top>=h){
                double lo=s_peak, hi=1.;
                double s=std::clamp(hi-(h-old)*(hi-lo)/(top-old),lo,hi);
                for(int it=0;it<55;++it){
                    const double value=flow(s,old,d,g), err=value-h;
                    if(std::abs(err)<2e-15 || hi-lo<3.e-15)break;
                    if(err>0)lo=s;else hi=s;
                    const double rate=target_drive(s,d,g)-value;
                    const double next=s+err*s/rate;
                    s=std::isfinite(next)&&next>lo&&next<hi ? next : (lo+hi)/2;
                }
                const double rate=target_drive(s,d,g)-h;
                // A zero transverse speed has no regular implicit derivative.
                if(!(rate>0)) { stats[0]=-1; stats[1]=rate; return; }
                const double k=coef_d(s), residual_factor=a/s;
                const double multiplier=h*residual_factor/rate;
                dv+=multiplier*s; dd0+=multiplier*k; dg+=multiplier*(1-s-k);
                v=end-h*residual_factor;
                ++events;min_rate=std::min(min_rate,rate);
            }
            vv[j]=v;dd[j]=dend;ww[j]=a*ww[j]+2*kd*d+2*kg*g;
            const double z=2*v,q=z*(1-z);
            const double pulse=q>0 ? .2*std::exp(4-1/q) : 0.;
            const double derivative=pulse!=0 ? 2*pulse*(1-2*z)/(q*q) : 0.;
            output[i]=T(ww[j]+pulse);
            local[4*i]=T(dv);local[4*i+1]=T(dd0);local[4*i+2]=T(dg);local[4*i+3]=T(derivative);
        }
    }
    stats[0]=events;stats[1]=min_rate;
}

template<class T> void adj(const T* local,const T* incoming,T* out,int B,int N,int D){
    const double a=std::exp(-.2),b=std::exp(-2.),kd=coef_d(a),kg=1-a-kd;
    for(int n=0;n<B;++n){
        std::vector<double> gv(D,0),gw(D,0),gd(D,0);
        for(int t=N-1;t>=0;--t)for(int j=0;j<D;++j){
            const int i=(n*N+t)*D+j;
            gv[j]+=incoming[i]*local[4*i+3];gw[j]+=incoming[i];
            out[i]=T(gv[j]*local[4*i+2]+gw[j]*2*kg+gd[j]*(1-b));
            const double previous_d=gv[j]*local[4*i+1]+gw[j]*2*kd+gd[j]*b;
            gv[j]*=local[4*i];gw[j]*=a;gd[j]=previous_d;
        }
    }
}
extern "C" void filtered32(const float* x,float* y,float* j,double* st,int b,int n,int d){filt(x,y,j,st,b,n,d);}
extern "C" void filtered64(const double* x,double* y,double* j,double* st,int b,int n,int d){filt(x,y,j,st,b,n,d);}
extern "C" void reverse32(const float* j,const float* cot,float* out,int b,int n,int d){adj(j,cot,out,b,n,d);}
extern "C" void reverse64(const double* j,const double* cot,double* out,int b,int n,int d){adj(j,cot,out,b,n,d);}
