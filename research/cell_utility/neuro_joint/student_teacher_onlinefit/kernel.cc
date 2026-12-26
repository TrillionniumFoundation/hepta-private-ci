// Only for previously verified, nonnegative simulation statistics.
#include <algorithm>
#include <array>
#include <cfenv>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <ctime>
#include <numeric>
#include <stdexcept>

namespace {
using I=std::int32_t;
using L=std::int64_t;
constexpr I n=85, Q=1<<24, S=1<<28, lim=8*Q, stages=5;
constexpr I timesteps[stages]={8,32,128,512,2048};
constexpr I unit=1;
constexpr char low='L', normal='N', transpose='T';
constexpr double zero=0,one=1,minus=-1;
using V=std::array<double,n>;
using A=std::array<double,n*n>;
using IV=std::array<I,n>;
using IA=std::array<I,n*n>;
using Six=std::array<IV,6>;
struct Report {
    Six q,f;
    I code[6],products[5],preconditioners[5];
    I changed,rank,used,fallback,reset,failure;
    L cpu[8],wall[8],step_cpu[5],step_wall[5];
};
enum Slot { apply, boot, direct, iterative, verify, recompute, refine, reset };
static_assert(sizeof(I)==4 && sizeof(L)==8);
void require(bool b) { if(!b) throw std::runtime_error("invalid state"); }
L timestamp(clockid_t id) {
    timespec t;
    require(clock_gettime(id,&t)==0);
    return L(t.tv_sec)*1000000000+t.tv_nsec;
}
struct Measure {
    Report& target;
    Slot k;
    L wall=timestamp(CLOCK_MONOTONIC),cpu=timestamp(CLOCK_THREAD_CPUTIME_ID);
    Measure(Report& result,Slot index):target(result),k(index){}
    ~Measure() {
        target.cpu[k]+=timestamp(CLOCK_THREAD_CPUTIME_ID)-cpu;
        target.wall[k]+=timestamp(CLOCK_MONOTONIC)-wall;
    }
};

extern "C" {
void scipy_dpotrf_(const char*,const I*,double*,const I*,I*);
void scipy_dpotrs_(const char*,const I*,const I*,const double*,const I*,double*,const I*,I*);
void scipy_dpotri_(const char*,const I*,double*,const I*,I*);
void scipy_dgemv_(const char*,const I*,const I*,const double*,const double*,const I*,
                  const double*,const I*,const double*,double*,const I*);
void scipy_dgemm_(const char*,const char*,const I*,const I*,const I*,const double*,const double*,
                  const I*,const double*,const I*,const double*,double*,const I*);
void scipy_dgeqp3_(const I*,const I*,double*,const I*,I*,double*,double*,const I*,I*);
void scipy_dgetrf_(const I*,const I*,double*,const I*,I*,I*);
void scipy_dgetrs_(const char*,const I*,const I*,const double*,const I*,const I*,double*,const I*,I*);
}
V matvec(const A& a,const V& x){
    V y;
    scipy_dgemv_(&normal,&n,&n,&one,a.data(),&n,x.data(),&unit,&zero,y.data(),&unit);
    return y;
}
double dot(const V& a,const V& b){return std::inner_product(a.begin(),a.end(),b.begin(),0.0);}
A chol(const A& a){
    A c=a;
    I info;
    scipy_dpotrf_(&low,&n,c.data(),&n,&info);
    require(!info);
    return c;
}
V solve(const A& c,const V& b){
    V x=b;
    I info;
    scipy_dpotrs_(&low,&n,&unit,c.data(),&n,x.data(),&n,&info);
    require(!info);
    return x;
}
A inverse(const A& c){
    A result=c;
    I info;
    scipy_dpotri_(&low,&n,result.data(),&n,&info);
    require(!info);
    for(I i=0;i<n;++i) for(I j=0;j<i;++j) result[i*n+j]=result[j*n+i];
    return result;
}

struct System {
    A h{},delta{};
    V b{};
    IA gram{};
    IV rhs{};
    System(){
        for(I i=0;i<n;++i) gram[i*n+i]=4;
    }
    bool advance(const std::int16_t* raw){
        bool change=false;
        for(I i=0;i<n;++i) {
            for(I j=i;j<n;++j){
                I d=*raw++;
                change|=d!=0;
                I x=gram[j*n+i]+d;
                require(x>=4*(i==j)&&x<=32767+4*(i==j));
                delta[j*n+i]=delta[i*n+j]=d;
                gram[j*n+i]=gram[i*n+j]=x;
                h[j*n+i]=h[i*n+j]=x;
            }
        }
        for(I i=0;i<n;++i) {
            I d=*raw++;
            change|=d!=0;
            rhs[i]+=d;
            require(0<=rhs[i]&&rhs[i]<=32767);
            b[i]=rhs[i];
        }
        return change;
    }
    L coarse(I i,const IV& q)const{
        L val=-L(Q)*rhs[i];
        for(I j=0;j<n;++j) val+=L(gram[i*n+j])*q[j];
        return val;
    }
    I certify(const IV& q,const IV& f)const{
        L g=S;
        for(I i=0;i<n;++i){
            if(std::abs(L(q[i]))>lim) return 101;
            g=std::min(g,S-2*std::abs(L(f[i])));
        }
        if(g<=0) return 102;
        L norm=0;
        for(I i=0;i<n;++i){
            L base=coarse(i,q);
            if(std::abs(base)>=(1<<26)) return 103;
            L residual=base*S;
            for(I j=0;j<n;++j) residual+=L(gram[i*n+j])*f[j];
            if(std::abs(residual)>=2*g) return 104;
            norm+=residual*residual;
            if(norm>=4*g*g) return 104;
        }
        return 0;
    }
    I test(const V& x,IV& q,IV& f)const{
        for(I i=0;i<n;++i){
            if(!std::isfinite(x[i])||std::abs(x[i])>64) return 105;
            q[i]=I(std::nearbyint(Q*x[i]));
            f[i]=I(std::nearbyint((Q*x[i]-q[i])*S));
        }
        return certify(q,f);
    }
};

// J spans the column space of a symmetric perturbation. Use D[:,J] D[J,J]^-1 D[J,:].
// QR decides only which proposal to try. It has no authority to accept that proposal.
bool edit(A& inv,const A& delta,I& rank){
    IV active{},pivots{};
    I m=0;
    for(I i=0;i<n;++i){
        for(I j=0;j<n;++j) if(delta[i*n+j]!=0) {active[m++]=i;break;}
    }
    rank=0;
    if(!m) return true;
    A block;
    for(I i=0;i<m;++i) for(I j=0;j<m;++j) block[i*m+j]=delta[active[i]*n+active[j]];
    V tau;
    std::array<double,4096> work;
    constexpr I budget=4096;
    I info;
    scipy_dgeqp3_(&m,&m,block.data(),&m,pivots.data(),tau.data(),work.data(),&budget,&info);
    if(info) return false;
    while(rank<m && std::abs(block[rank*m+rank])>1e-9) ++rank;
    if(rank==0) return false;
    const I r=rank;
    IV index{};
    A a,w,b;
    for(I i=0;i<r;++i){
        index[i]=active[pivots[i]-1];
        for(I k=0;k<n;++k) a[i*n+k]=delta[index[i]*n+k];
    }
    for(I i=0;i<r;++i) for(I j=0;j<r;++j) block[i*r+j]=delta[index[i]*n+index[j]];
    scipy_dgemm_(&normal,&normal,&n,&r,&n,&one,inv.data(),&n,a.data(),&n,&zero,w.data(),&n);
    scipy_dgemm_(&transpose,&normal,&r,&r,&n,&one,a.data(),&n,w.data(),&n,&one,block.data(),&r);
    for(I j=0;j<n;++j) for(I i=0;i<r;++i) b[j*r+i]=w[i*n+j];
    scipy_dgetrf_(&r,&r,block.data(),&r,pivots.data(),&info);
    if(info) return false;
    scipy_dgetrs_(&normal,&r,&n,block.data(),&r,pivots.data(),b.data(),&r,&info);
    if(info) return false;
    scipy_dgemm_(&normal,&normal,&n,&n,&r,&minus,w.data(),&n,b.data(),&r,&one,inv.data(),&n);
    for(I i=0;i<n;++i) for(I j=0;j<i;++j)
        inv[i*n+j]=inv[j*n+i]=(inv[i*n+j]+inv[j*n+i])*0.5;
    return true;
}

struct Algorithm {
    I method;
    bool started=false,waiting=false;
    IV old{},offset{};
    A memory{};
    System system;

    explicit Algorithm(I k):method(k){require(0<=k&&k<=4);}
    bool trial(const V& x,I j,Report& r){
        Measure record(r,verify);
        r.code[j]=system.test(x,r.q[j],r.f[j]);
        if(r.code[j]!=0) return false;
        r.used=j+1;
        r.q[5]=r.q[j];r.f[5]=r.f[j];r.code[5]=0;
        return true;
    }

    // Each checkpoint is a cumulative budget of multiplications by the NEW Gram matrix.
    // The initial gradient in either CG variant counts as its first product.
    bool iterate(Report& r){
        V x{},y{},res{},direction{};
        double scale=0,beta=0,prior=0;
        bool stopped=false;
        I steps=0,conditioned=0;
        for(I k=0;k<stages;++k){
            {
                Measure record(r,iterative);
                if(!k){
                    for(I i=0;i<n;++i) x[i]=double(old[i])/Q;
                    y=x;
                    if(method==2){
                        for(I i=0;i<n;++i){
                            auto start=system.h.begin()+i*n;
                            scale=std::max(scale,std::accumulate(start,start+n,0.0));
                        }
                        beta=(std::sqrt(scale)-2)/(std::sqrt(scale)+2);
                    } else {
                        V u=matvec(system.h,x);
                        ++steps;
                        for(I i=0;i<n;++i) res[i]=system.b[i]-u[i];
                    }
                }
                while(!stopped && steps<timesteps[k]){
                    if(method==2){
                        V g=matvec(system.h,y);
                        ++steps;
                        for(I i=0;i<n;++i){
                            double v=y[i]-(g[i]-system.b[i])/scale;
                            y[i]=v+beta*(v-x[i]);x[i]=v;
                        }
                    } else {
                        if(dot(res,res)<1e-52){stopped=true;break;}
                        V z=method==4?solve(memory,res):res;
                        conditioned+=(method==4);
                        double rz=dot(res,z);
                        if(!(rz>0)){stopped=true;break;}
                        double mix=prior==0?0:rz/prior;
                        for(I i=0;i<n;++i) direction[i]=z[i]+mix*direction[i];
                        V hd=matvec(system.h,direction);
                        ++steps;
                        double denominator=dot(direction,hd);
                        if(!(denominator>0)){stopped=true;break;}
                        double alpha=rz/denominator;
                        for(I i=0;i<n;++i){
                            x[i]+=alpha*direction[i];res[i]-=alpha*hd[i];
                        }
                        prior=rz;
                    }
                }
                r.products[k]=steps;
                r.preconditioners[k]=conditioned;
            }
            bool ok=trial(x,k,r);
            r.step_cpu[k]=r.cpu[iterative]+r.cpu[verify];
            r.step_wall[k]=r.wall[iterative]+r.wall[verify];
            if(ok) return true;
        }
        return false;
    }

    bool recover(Report& r){
        A c;
        {
            Measure record(r,recompute);
            r.fallback=1;
            c=chol(system.h);
            V x=solve(c,system.b);
            r.code[5]=system.test(x,r.q[5],r.f[5]);
            r.failure=r.code[5];
        }
        if(method==1){
            Measure record(r,reset);
            memory=inverse(c);
            r.reset=1;
        }
        if(!r.code[5]) return true;
        {
            Measure record(r,refine);
            r.fallback=2;
            V z{};
            for(I i=0;i<n;++i) z[i]=-double(system.coarse(i,r.q[5]));
            z=solve(c,z);
            for(I i=0;i<n;++i){
                require(std::isfinite(z[i])&&std::abs(z[i])<7);
                r.f[5][i]=I(std::nearbyint(z[i]*S));
            }
            r.code[5]=system.certify(r.q[5],r.f[5]);
            if(!r.code[5]) return true;
        }
        // The caller has to supply its independently recomputed exact head before moving on.
        r.fallback=3;waiting=true;
        return false;
    }

    I next(const std::int16_t* data,Report& r){
        require(!waiting&&std::fegetround()==FE_TONEAREST);
        r=Report{};
        std::fill_n(r.code,6,-1);r.rank=-1;
        {
            Measure record(r,apply);
            r.changed=system.advance(data);
        }
        if(started&&!r.changed){
            r.q[5]=old;r.f[5]=offset;r.code[5]=-2;
            return 0;
        }
        bool ok=false;
        if(!started){
            V x;
            {
                Measure record(r,boot);
                A c=chol(system.h);
                x=solve(c,system.b);
                if(method==1) memory=inverse(c);
                if(method==4) memory=c;
            }
            ok=trial(x,0,r);
        } else if(method<=1) {
            V x;
            bool valid=true;
            {
                Measure record(r,direct);
                if(method==0) x=solve(chol(system.h),system.b);
                else {
                    valid=edit(memory,system.delta,r.rank);
                    if(valid) x=matvec(memory,system.b);
                }
            }
            if(valid) ok=trial(x,0,r);
            else r.code[0]=106;
        } else ok=iterate(r);
        started=true;
        if(!ok&&!recover(r)) return 1;
        old=r.q[5];offset=r.f[5];
        return 0;
    }
};
}

extern "C" std::size_t report_size(){return sizeof(Report);}
extern "C" void* begin_stream(int method){
    try {return new Algorithm(method);} catch(...) {return nullptr;}
}
extern "C" void end_stream(void* state){delete static_cast<Algorithm*>(state);}
extern "C" int update_stream(void* state,const std::int16_t* data,Report* report){
    try {return static_cast<Algorithm*>(state)->next(data,*report);}
    catch(...){return -1;}
}
extern "C" int admit_precise(void* state,const I* q){
    auto& x=*static_cast<Algorithm*>(state);
    if(!x.waiting) return -1;
    for(I j=0;j<n;++j) if(std::abs(L(q[j]))>lim) return -1;
    std::copy_n(q,n,x.old.begin());
    x.offset.fill(0);x.waiting=false;
    return 0;
}
extern "C" int check_bound(const std::int16_t* stats,const I* q,const I* f){
    try {
        System source;
        source.advance(stats);
        IV a,b;
        std::copy_n(q,n,a.begin());std::copy_n(f,n,b.begin());
        return source.certify(a,b);
    } catch(...) {return -1;}
}
