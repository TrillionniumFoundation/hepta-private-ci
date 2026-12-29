// CPU binary-stream predictors. The next outcome is never an argument to step().
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstddef>

namespace {
constexpr double contrast = .7285917876150405;
constexpr double spans[2] = {.91, .135};
constexpr int capacity = 128;

struct Coeff {
    double db, da, cross, ready, target;
    Coeff(double sign, double dt) {
        const double y=.825-.4*sign, z=std::exp(-y), gap=-std::expm1(-y);
        const double call=gap*gap*(469./2474*(2+z)+2944./11133*(3+2*z+z*z))+
                          640./3711*(y*z*z*z*z-gap);
        const double put=(1+3*y)*std::exp(-3*y), hit=(.625+.5*y)*z*z;
        const double rate=.5+hit;
        ready=.5/rate;
        target=(3*call+9*put+4*ready*hit)/16;
        db=std::exp(-.75*dt);
        da=std::exp(-rate*dt);
        cross=.1875*hit*(db-da)/(rate-.75);
    }
};
const Coeff fields[2][2]={{{-1.,.91},{1.,.91}},{{-1.,.135},{1.,.135}}};

struct Rates {
    double a[2][3];
    Rates() {
        for(int j=0;j<2;j++){
            a[j][0]=std::exp(-.75*spans[j]*.5);
            a[j][1]=std::exp(-.75*spans[j]);
            a[j][2]=std::exp(-.75*spans[j]*2);
        }
    }
};
const Rates rates;

template<bool coupled>
struct Renewal {
    double b[2][2]={{.5,.5},{.5,.5}}, u[2][2]={{.5,.5},{.5,.5}};
    static constexpr int count=2;
    void step(int y,double* out) {
        for(int j=0;j<2;j++){
            for(int r=0;r<2;r++){
                const Coeff& c=fields[j][r^y];
                double& boundary=b[j][r]; double& ready=u[j][r];
                boundary=c.db*boundary+(1-c.db)*c.target+
                         (coupled ? c.cross*(ready-c.ready) : 0.);
                ready=c.da*ready+(1-c.da)*c.ready;
            }
            out[j]=.5+1.5*(b[j][0]-b[j][1])/contrast;
        }
    }
};

struct Diagonal {
    double z[2]={.5,.5};
    static constexpr int count=2;
    void step(int y,double* out) {
        for(int j=0;j<2;j++) {
            z[j]=rates.a[j][1]*z[j]+(1-rates.a[j][1])*y;
            out[j]=z[j];
        }
    }
};

template<bool split,bool gated>
struct Selective {
    double z[2][4]={{.5,.5,.5,.5},{.5,.5,.5,.5}};
    int prev=-1;
    static constexpr int count=split ? 6 : 2;
    void step(int y,double* out) {
        for(int j=0;j<2;j++){
            double* v=z[j];
            int motion=prev<0 ? 1 : (prev==y ? 0 : 2);
            for(int k=0;k<4;k++) {
                int q=gated && k==1 ? motion : 1;
                const double a=gated && k>1 && prev!=k-2 ? 1. : rates.a[j][q];
                v[k]=a*v[k]+(1-a)*y;
            }
            if(split) {
                out[j]=v[0];
                out[j+2]=v[1];
                out[j+4]=v[2+y];
            } else {
                out[j]=.5*v[0]+.25*(v[1]+v[2+y]);
            }
        }
        prev=y;
    }
};

struct Beta {
    int n=0, successes=0;
    static constexpr int count=1;
    void step(int y,double* p) { successes+=y; ++n; *p=(successes+.5)/(n+1.); }
};
struct EMA {
    double value=.5;
    static constexpr int count=1;
    void step(int y,double* p) { value=.8*value+.2*y; *p=value; }
};
struct Markov {
    int counts[2][2]={{0,0},{0,0}},prev=-1;
    static constexpr int count=1;
    void step(int y,double* p) {
        if(prev>=0) ++counts[prev][y];
        prev=y;
        *p=(counts[y][1]+.5)/(counts[y][0]+counts[y][1]+1.);
    }
};
template<int h>
struct Change {
    // Only sessions of length <=128 are supported.
    double mass[capacity+1]={1.};
    uint16_t seen[capacity+1]={};
    int n=0;
    static constexpr int count=1;
    void step(int y,double* p) {
        double total=0.;
        for(int t=0;t<=n;t++){
            const double prob=(seen[t]+.5)/(t+1.);
            mass[t]*=y ? prob : 1-prob;
            total+=mass[t];
        }
        double pred=.5/h;
        for(int t=n;t>=0;t--){
            mass[t+1]=(1.-1./h)*mass[t]/total;
            seen[t+1]=seen[t]+y;
            pred+=mass[t+1]*(seen[t+1]+.5)/(t+2.);
        }
        mass[0]=1./h;
        seen[0]=0;
        ++n;
        *p=pred;
    }
};
struct Plain {
    Beta beta;
    Markov markov;
    EMA ema;
    Change<128> rare;
    Change<16> frequent;
    static constexpr int count=6;
    void step(int y,double* p) {
        beta.step(y,p);
        markov.step(y,p+1);
        ema.step(y,p+2);
        rare.step(y,p+3);
        frequent.step(y,p+4);
        p[5]=y ? .99 : .01;
    }
};

struct CTW {
    // Depth-five context tree weighting, with zero-padded initial suffix.
    static constexpr int count=1;
    unsigned prev=0;
    double local[31];
    uint16_t count0[63]={},count1[63]={};
    CTW(){ for (double& v:local) v=.5; }

    double walk(int y) {
        int ix=0;
        int path[6]={0};
        for(int k=1;k<=5;k++) {
            ix=ix*2+1+((prev>>(k-1))&1);
            path[k]=ix;
        }
        double mix=0.;
        for(int d=5;d>=0;d--){
            const int i=path[d];
            const double p=(count1[i]+.5)/(count0[i]+count1[i]+1.);
            if(d==5) mix=p;
            else {
                double& w=local[i];
                mix=w*p+(1-w)*mix;
                if(y>=0) w*=y ? p/mix : (1-p)/(1-mix);
            }
            if(y==1) ++count1[i];
            if(y==0) ++count0[i];
        }
        return mix;
    }
    void step(int y,double* p) {
        walk(y);
        prev=((prev<<1)|y)&31;
        *p=walk(-1);
    }
};

template<class A,class B>
struct Joint {
    A a; B b;
    static constexpr int count=A::count+B::count;
    void step(int y,double* p) { a.step(y,p); b.step(y,p+A::count); }
};

template<class Predictor>
struct Mean {
    Predictor f;
    double step(int y,int) {
        double p[Predictor::count];
        f.step(y,p);
        double total=0.;
        for(double x:p) total+=x;
        return total/Predictor::count;
    }
};

template<class Predictor>
struct Blend {
    static constexpr int k=Predictor::count;
    Predictor f;
    double old[k]={};
    double weight[k];
    Blend(){ for(double& x:weight) x=1./k; }
    double step(int y,int t) {
        if(t){
            double den=0.;
            for(int i=0;i<k;i++){
                const double q=std::clamp(old[i],.001,.999);
                weight[i]*=y ? q : 1-q;
                den+=weight[i];
            }
            const double transfer=1./(t+8.);
            for(double& m:weight) m=(1-transfer)*m/den+transfer/k;
        }
        f.step(y,old);
        double s=0.;
        for(int i=0;i<k;i++) s+=weight[i]*old[i];
        return s;
    }
};

template<class A>
size_t predict(const uint8_t* x, const int32_t* sizes, int n, double* out) {
    int cursor=0;
    for(int i=0;i<n;i++){
        A model;
        for(int t=0;t<sizes[i]-1;t++){
            out[cursor+t]=model.step(x[cursor+t],t);
        }
        out[cursor+sizes[i]-1]=.5; // unused slot
        cursor+=sizes[i];
    }
    return sizeof(A);
}

using Core=Renewal<true>;
using Dropped=Renewal<false>;
using Static=Selective<false,false>;
using Route=Selective<false,true>;
using Multi=Selective<true,true>;
template<class T> using With=Blend<Joint<Plain,T>>;
}
extern "C" size_t predict_panel(int method,const uint8_t* x,const int32_t* lengths,int n,int total,double* out) {
    if(n<1 || total<1 || !x || !lengths || !out) return 0;
    int remain=total;
    for(int i=0;i<n;i++){
        if(lengths[i]<2 || lengths[i]>capacity || lengths[i]>remain) return 0;
        remain-=lengths[i];
    }
    if(remain) return 0;
#define RUN(index,T) case index: return predict<T>(x,lengths,n,out)
    switch(method) {
        RUN(0,Mean<Beta>);
        RUN(1,Mean<EMA>);
        RUN(2,Mean<Markov>);
        RUN(3,Mean<Change<16>>);
        RUN(4,Mean<CTW>);
        RUN(5,Blend<Plain>);
        RUN(6,Mean<Core>);
        RUN(7,Mean<Dropped>);
        RUN(8,Mean<Diagonal>);
        RUN(9,Mean<Static>);
        RUN(10,Mean<Route>);
        RUN(11,Blend<Multi>);
        RUN(12,With<Core>);
        RUN(13,With<Dropped>);
        RUN(14,With<Diagonal>);
        RUN(15,With<Route>);
        RUN(16,With<Multi>);
        RUN(17,With<CTW>);
    }
    return 0;
}
