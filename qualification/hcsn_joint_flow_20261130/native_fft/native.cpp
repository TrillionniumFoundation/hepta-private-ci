#include <algorithm>
#include <array>
#include <cmath>
#include <cstring>
#include <exception>
#include <limits>
#include <memory>
#include <stdexcept>
#include <vector>

// The ABI declarations support runtime-only FFTW installations. Use the installed
// vendor header whenever the FFTW development package is available.
#if __has_include(<fftw3.h>)
#include <fftw3.h>
#else
extern "C" {
typedef double fftw_complex[2];
typedef struct fftw_plan_s* fftw_plan;
double* fftw_alloc_real(size_t);
fftw_complex* fftw_alloc_complex(size_t);
fftw_plan fftw_plan_dft_r2c_1d(int, double*, fftw_complex*, unsigned);
fftw_plan fftw_plan_dft_c2r_1d(int, fftw_complex*, double*, unsigned);
void fftw_execute(const fftw_plan);
void fftw_destroy_plan(fftw_plan);
void fftw_free(void*);
}
constexpr unsigned FFTW_ESTIMATE=64U;
#endif

namespace {
using Vec=std::vector<double>;
using Port=std::array<double,5>;
constexpr double sigma=.23, dt=.12, wall_gain=.18, mu0=.08-.02-sigma*sigma/2;
const double width=sigma*std::sqrt(dt), scale=std::exp(wall_gain);

double cdf(double z){return .5*std::erfc(-z/std::sqrt(2.));}
double interval(double lo,double hi){
    if(lo+hi>0.)return cdf(-lo)-cdf(-hi);
    return cdf(hi)-cdf(lo);
}
int smooth_length(int n){
    for(;;++n){
        int q=n;
        for(int p: {2,3,5,7})while(q%p==0)q/=p;
        if(q==1)return n;
    }
}

struct State {
    Vec p;double rest,logwall,equity,put;
    State(int n,int reset,double e,double q):p(n,0.),rest(0.),logwall(0.),equity(e),put(q){p[reset]=1.;}
};
struct Workspace {
    int n,reset,L,nf;
    Vec g,e,q,pa,pi,ta,ti,primary,image,pnext,mirror_scale;
    double* realbuf=nullptr;fftw_complex* freq=nullptr;
    fftw_plan fwd=nullptr,rev=nullptr;
    std::vector<std::array<double,2>> saved;
    Workspace(int sites,int r,const double* x,const double* ex,const double* qx)
        :n(sites),reset(r),L(smooth_length(3*sites-2)),nf(L/2+1),g(x,x+n),e(ex,ex+n),q(qx,qx+n),
        pa(n),pi(n),ta(2*n-1),ti(2*n-1),primary(n),image(n),pnext(n),mirror_scale(n),saved(nf) {
        realbuf=fftw_alloc_real(L);freq=fftw_alloc_complex(nf);
        if(realbuf&&freq){
            fwd=fftw_plan_dft_r2c_1d(L,realbuf,freq,FFTW_ESTIMATE);
            rev=fftw_plan_dft_c2r_1d(L,freq,realbuf,FFTW_ESTIMATE);
        }
        if(!realbuf||!freq||!fwd||!rev){
            clear();
            throw std::runtime_error("FFTW allocation or plan failed");
        }
    }
    Workspace(const Workspace&)=delete;
    Workspace& operator=(const Workspace&)=delete;
    void clear(){
        if(fwd)fftw_destroy_plan(fwd);
        if(rev)fftw_destroy_plan(rev);
        if(freq)fftw_free(freq);
        if(realbuf)fftw_free(realbuf);
    }
    ~Workspace(){clear();}
    void transform(const Vec& input){
        std::copy(input.begin(),input.end(),realbuf);
        std::fill(realbuf+input.size(),realbuf+L,0.);
        fftw_execute(fwd);
    }
    void convolve(const Vec& a,const Vec& b,Vec& result){
        transform(a);
        for(int i=0;i<nf;++i)saved[i]={freq[i][0],freq[i][1]};
        transform(b);
        for(int i=0;i<nf;++i){
            const double re=freq[i][0],im=freq[i][1];
            freq[i][0]=re*saved[i][0]-im*saved[i][1];
            freq[i][1]=re*saved[i][1]+im*saved[i][0];
        }
        fftw_execute(rev);
        for(int i=0;i<n;++i)result[i]=realbuf[n-1+i]/L;
    }
    Port step(State& st,double drive,double wall,const double* gain){
        const double mu=mu0+gain[0]*drive+gain[1]*(e[reset]-st.equity)+gain[2]*(q[reset]-st.put);
        const double jump=wall-st.logwall,h=g[1]-g[0],md=mu*dt;
        const double a=std::max(0.,-2*mu*h/(sigma*sigma)),hw=h/(2*width);
        const double edge0=(g[0]+g[1])/2,edgeN=(g[n-1]+g[n-2])/2;
        double low=0.,high=0.,hit=0.;
        for(int i=0;i<n;++i){
            const double x=std::max(g[i]-jump,0.);
            const bool positive=g[i]>jump;
            const double c=std::exp(-2*mu*x/(sigma*sigma));
            const double image_above=c*cdf((-x+md)/width);
            mirror_scale[i]=std::exp(-a*i);
            pa[i]=positive?st.p[i]:0.;
            pi[n-1-i]=image_above>2e-17?pa[i]*c*mirror_scale[i]:0.;
            if(!positive){hit+=st.p[i];continue;}
            hit+=st.p[i]*(cdf((-x-md)/width)+image_above);
            low+=pa[i]*(interval((-x-md)/width,(edge0-x-md)/width)
                      -c*interval((x-md)/width,(edge0+x-md)/width));
            high+=pa[i]*(cdf((x+md-edgeN)/width)-c*cdf((-edgeN-x+md)/width));
        }
        for(int k=0;k<2*n-1;++k){
            const double z=-std::abs(((k+1-n)*h+jump-md)/width);
            ta[k]=cdf(z+hw)-cdf(z-hw);
            const double v=-std::abs((k*h+2*g[0]-jump-md)/width);
            ti[k]=(cdf(v+hw)-cdf(v-hw))*std::exp(a*k);
        }
        convolve(pa,ta,primary);convolve(pi,ti,image);
        for(int j=0;j<n;++j)pnext[j]=std::max(0.,primary[j]-image[j]*mirror_scale[j]);
        pnext[0]=std::max(0.,low);pnext[n-1]=std::max(0.,high);
        pnext[reset]+=st.rest;st.p.swap(pnext);st.rest=hit;st.logwall=wall;
        double m=0.,ep=0.,qp=0.,total=hit;
        for(int j=0;j<n;++j){m+=st.p[j]*g[j];ep+=st.p[j]*e[j];qp+=st.p[j]*q[j];total+=st.p[j];}
        if(!std::isfinite(total)||std::abs(total-1.)>1e-9)
            throw std::runtime_error("probability mass outside tolerance");
        st.equity=ep*std::exp(wall);st.put=qp*std::exp(wall);
        return {hit,m/.56,(wall/wall_gain+1)/2,st.equity/scale,st.put/scale};
    }
    void encode(const double* x,int rows,int dims,const double* gains,double* out){
        constexpr int ticks=20;
        for(int i=0;i<rows;++i){
            for(int j=0;j<dims;++j){
                State first(n,reset,e[reset],q[reset]),second(n,reset,e[reset],q[reset]);
                for(int t=0;t<ticks;++t){
                    const size_t pos=(static_cast<size_t>(i)*ticks+t)*dims;
                    const double drive=std::tanh(x[pos+j]);
                    const double other=dims>1?std::tanh(x[pos+(j+1)%dims]):(t?std::tanh(x[pos-1]):0.);
                    Port h1=step(first,drive,wall_gain*other,gains);
                    double u=std::tanh(2*(h1[0]-.10)+h1[1]-.45+h1[3]-h1[4]);
                    double w=wall_gain*std::tanh(.75*(2*h1[2]-1)+h1[0]-.10);
                    Port h2=step(second,u,w,gains+3);
                    const size_t start=((static_cast<size_t>(i)*4+t/5)*dims+j)*5;
                    for(int k=0;k<5;++k)out[start+k]+=h2[k]/5;
                }
            }
        }
    }
};
}
extern "C" void* hepta_create(int n,int reset,const double* grid,const double* e,const double* q){
    if(n<3||reset<0||reset>=n||!grid||!e||!q)return nullptr;
    try{return new Workspace(n,reset,grid,e,q);}catch(...){return nullptr;}
}
extern "C" int hepta_encode(void* h,const double* x,int rows,int dims,const double* gains,double* out){
    if(!h||!x||!gains||!out||rows<0||dims<1)return 1;
    try{std::fill(out,out+static_cast<size_t>(rows)*4*dims*5,0.);
        static_cast<Workspace*>(h)->encode(x,rows,dims,gains,out);return 0;}catch(...){return 2;}
}
extern "C" void hepta_destroy(void* h){delete static_cast<Workspace*>(h);}
