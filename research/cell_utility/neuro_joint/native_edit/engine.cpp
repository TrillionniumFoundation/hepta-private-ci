// Local research kernel. Row-major LP64 CBLAS and LAPACKE through the same SciPy wheel.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <limits>
#include <stdexcept>
#include <unordered_map>
#include <vector>

extern "C" {
void scipy_cblas_dsyrk(int,int,int,int,int,double,const double*,int,double,double*,int);
void scipy_cblas_dgemm(int,int,int,int,int,int,double,const double*,int,const double*,int,double,double*,int);
void scipy_cblas_dgemv(int,int,int,int,double,const double*,int,const double*,int,double,double*,int);
int scipy_LAPACKE_dpotrf(int,char,int,double*,int);
int scipy_LAPACKE_dpotri(int,char,int,double*,int);
int scipy_LAPACKE_dpotrs(int,char,int,int,const double*,int,double*,int);
}

namespace {
constexpr int F=64, D=65, U=5, P=320, M=21, LIMIT=16384;
constexpr int ROW=101, NO=111, TRANS=112, LOWER=122;
constexpr double Q=16777216., RIDGE=4., LAMBDA=.25;
using Vec = std::vector<double>;
using Gate = std::array<double,U>;
using Square = std::array<double,D*D>;
using Head = std::array<double,D>;

void require(bool ok) {
    if (!ok) throw std::invalid_argument("invalid shape, state or arithmetic");
}
double dot(const double* a, const double* b, int n) {
    double s=0.;
    for (int i=0;i<n;++i) s+=a[i]*b[i];
    return s;
}
double sig(const double* u,const double* t) {return 1./(1.+std::exp(-dot(u,t,U)));}
uint64_t tick(double v) {
    require(v>=0. && v<=1. && v*Q==std::floor(v*Q));
    return static_cast<uint64_t>(v*Q);
}
void symmetrize(double* a,int n) {
    for (int i=0;i<n;++i) for (int j=0;j<i;++j) a[j*n+i]=a[i*n+j];
}
void moments(const double* z, const double* y, int n, int d, double* g, double* b, bool add) {
    scipy_cblas_dsyrk(ROW,LOWER,TRANS,d,n,1.,z,d,add?1.:0.,g,d);
    scipy_cblas_dgemv(ROW,TRANS,n,d,1.,z,d,y,1,add?1.:0.,b,1);
    if (!add) for(int i=0;i<d;++i) g[i*d+i]+=RIDGE;
    symmetrize(g,d);
}
void solve(double* factor,double* w,int d,bool inverse) {
    require(scipy_LAPACKE_dpotrf(ROW,'L',d,factor,d)==0);
    require(scipy_LAPACKE_dpotrs(ROW,'L',d,1,factor,d,w,1)==0);
    if (inverse) {
        require(scipy_LAPACKE_dpotri(ROW,'L',d,factor,d)==0);
        symmetrize(factor,d);
    }
}
double residual(const double* z,const double* y,int n,int d,const double* w,double* out) {
    std::copy_n(y,n,out);
    scipy_cblas_dgemv(ROW,NO,n,d,1.,z,d,w,1,-1.,out,1);
    return dot(out,out,n)+RIDGE*dot(w,w,d);
}

struct Bucket {
    Gate u;
    std::vector<int> rows;
    double target=0., probability=0.;
    explicit Bucket(Gate features):u(features){}
};
struct Count {
    uint64_t forward=0, backward=0, sigmoid=0, solves=0, candidates=0, active_visits=0;
    uint64_t refreshed=0, swaps=0, inverse=0, ties=0;
    double drift=0.;
};
struct Engine {
    std::array<std::vector<Bucket>,F> buckets;
    std::array<std::unordered_map<uint64_t,int>,F> indexes;
    Vec base,y,z,err,context,delta,values;
    std::array<double,P> theta{};
    Square gram{}, inv{}, cold{};
    Head rhs{}, head{}, cold_b{};
    std::array<double,D*M> cross{}, product{};
    double loss=0.;
    Count count;
    bool started=false, editing=false, terminal=false;
    int cursor=0, summed=0;
    int n() const {return static_cast<int>(y.size());}

    // Inputs are row major N x 4 x 64, labels signed. Validated before changing state.
    void append(const double* x,const double* label,int size) {
        require(!started && size>0 && size<=LIMIT-n());
        for (int r=0;r<size;++r) {
            require(std::abs(label[r])==1.);
            const double* p=x+r*4*F;
            for (int j=0;j<2*F;++j) require(p[j]==0. || p[j]==1.);
            for (int j=2*F;j<4*F;++j) tick(p[j]);
        }
        int begin=n();
        base.resize((begin+size)*D);
        y.insert(y.end(),label,label+size);
        for(int r=0;r<size;++r) {
            const double* p=x+r*4*F;
            std::copy_n(p,F,base.data()+(r+begin)*D);
            base[(r+begin)*D+F]=1.;
            for(int j=0;j<F;++j) {
                double cur=p[j], lag=p[F+j], e=p[2*F+j], s=p[3*F+j];
                if (cur==s) continue;
                uint64_t key=(uint64_t(cur)<<51)|(uint64_t(lag)<<50)|
                             (uint64_t(e*Q)<<25)|uint64_t(s*Q);
                auto& bin=buckets[j];
                auto pair=indexes[j].emplace(key, int(bin.size()));
                if(pair.second) bin.emplace_back(Gate{cur,lag,e,s,1.});
                Bucket& a=bin.at(pair.first->second);
                a.rows.push_back(r+begin);
                a.target+=label[r];
            }
        }
    }

    void forward(const double* pars) {
        count.forward++;
        z=base;
        for(int j=0;j<F;++j) {
            count.sigmoid+=buckets[j].size();
            for(auto& a:buckets[j]) {
                double p=sig(a.u.data(),pars+j*U);
                a.probability=p;
                double h=a.u[0]+p*(a.u[3]-a.u[0]);
                for(int r:a.rows) z[r*D+j]=h;
            }
        }
    }
    void refit(bool inverse) {
        moments(z.data(),y.data(),n(),D,gram.data(),rhs.data(),false);
        inv=gram;
        head=rhs;
        solve(inv.data(),head.data(),D,inverse);
        count.solves++;
        count.inverse+=inverse;
    }
    double score(const double* param,const double* w) {
        err.resize(n());
        double a=residual(z.data(),y.data(),n(),D,w,err.data())+LAMBDA*dot(param,param,P);
        require(std::isfinite(a));
        return a;
    }
    void init(bool direct) {
        require(!started && n()>0 && summed==0);
        started=true;
        editing=direct;
        forward(theta.data());
        refit(direct);
        loss=score(theta.data(),head.data());
    }
    void eval(const double* param,bool reduced,double* grad,double* weights,double* objective) {
        require(started && !editing && !terminal);
        forward(param);
        if(reduced) refit(false);
        else std::copy_n(param+P,D,head.data());
        *objective=score(param,head.data());
        count.backward++;
        for(int k=0;k<P;++k) grad[k]=2.*LAMBDA*param[k];
        for(int j=0;j<F;++j) for(const auto& a:buckets[j]) {
            double sum=0.;
            for(int r:a.rows) sum+=err[r];
            double scale=2.*head[j]*sum*(a.u[3]-a.u[0])*a.probability*(1.-a.probability);
            for(int k=0;k<U;++k) grad[j*U+k]+=scale*a.u[k];
        }
        if(!reduced) {
            scipy_cblas_dgemv(ROW,TRANS,n(),D,2.,z.data(),D,err.data(),1,0.,grad+P,1);
            for(int j=0;j<D;++j) grad[P+j]+=2.*RIDGE*head[j];
        }
        std::copy(head.begin(),head.end(),weights);
    }
    // Exact conditional block inverse. The complement omits j, represented by a zero row and column.
    bool step(const double* menu) {
        require(started && editing && !terminal && cursor<5*F);
        const int j=cursor%F;
        ++cursor;
        if(buckets[j].empty()) return false;
        const int m=int(buckets[j].size());
        context.assign(m*D,0.);
        delta.resize(m*M);
        values.resize(m*M);
        std::array<Gate,M> options{};
        std::array<double,M> diag{}, targets{}, gain{};
        const double scale=std::ldexp(2.,-((cursor-1)/F));
        for(int k=0;k<M;++k) {
            targets[k]=rhs[j];
            diag[k]=gram[j*D+j];
            for(int i=0;i<U;++i) options[k][i]=theta[j*U+i]+scale*menu[k*U+i];
        }
        count.sigmoid+=m*M;
        count.candidates+=M;
        count.refreshed+=m*D;
        for(int b=0;b<m;++b) {
            const auto& a=buckets[j][b];
            count.active_visits+=a.rows.size();
            double* sum=context.data()+b*D;
            for(int r:a.rows) {
                const double* row=z.data()+r*D;
                for(int t=0;t<D;++t) sum[t]+=row[t];
            }
            double old=z[a.rows.front()*D+j];
            for(int k=0;k<M;++k) {
                double p=sig(a.u.data(),options[k].data());
                double v=a.u[0]+p*(a.u[3]-a.u[0]);
                double d=v-old;
                values[b*M+k]=v;
                delta[b*M+k]=d;
                targets[k]+=a.target*d;
                diag[k]+=a.rows.size()*d*(v+old);
            }
        }
        scipy_cblas_dgemm(ROW,TRANS,NO,D,M,m,1.,context.data(),D,delta.data(),M,0.,cross.data(),M);
        Square E;
        Head u;
        const double pivot=inv[j*D+j];
        require(pivot>0.);
        for(int i=0;i<D;++i) {
            double r=inv[i*D+j]/pivot;
            u[i]=head[i]-r*head[j];
            for(int k=0;k<D;++k)
                E[i*D+k]=(i==j || k==j) ? 0. : inv[i*D+k]-r*inv[j*D+k];
            for(int k=0;k<M;++k) cross[i*M+k]=i==j ? 0. : cross[i*M+k]+gram[i*D+j];
        }
        scipy_cblas_dgemm(ROW,NO,NO,D,M,D,1.,E.data(),D,cross.data(),M,0.,product.data(),M);
        for(int i=0;i<D;++i) for(int k=0;k<M;++k) {
            targets[k]-=u[i]*cross[i*M+k];
            diag[k]-=cross[i*M+k]*product[i*M+k];
        }
        for(int k=0;k<M;++k) {
            require(diag[k]>=RIDGE-1.e-6);
            gain[k]=targets[k]*targets[k]/diag[k]-LAMBDA*dot(options[k].data(),options[k].data(),U);
            require(std::isfinite(gain[k]));
        }
        const double max=*std::max_element(gain.begin(),gain.end());
        int pick=-1;
        for(int k=0;k<M;++k) if(max-gain[k]<=1.e-8) {
            if(pick>=0) {++count.ties; break;}
            pick=k;
        }
        require(pick>=0);
        if(gain[pick]<=gain[0]+1.e-10) return false;
        std::copy(options[pick].begin(),options[pick].end(),theta.data()+j*U);
        double yy=rhs[j], xx=gram[j*D+j];
        for(int b=0;b<m;++b) {
            const auto& a=buckets[j][b];
            double v=values[b*M+pick], d=delta[b*M+pick];
            yy+=a.target*d;
            xx+=a.rows.size()*d*(2.*v-d);
            for(int r:a.rows) z[r*D+j]=v;
        }
        rhs[j]=yy;
        Head vector;
        for(int i=0;i<D;++i) {
            gram[i*D+j]=gram[j*D+i]=i==j ? xx : cross[i*M+pick];
            vector[i]=i==j ? -1. : product[i*M+pick];
        }
        const double factor=1./diag[pick];
        u[j]=0.;
        for(int i=0;i<D;++i) {
            head[i]=u[i]-vector[i]*targets[pick]*factor;
            for(int k=0;k<D;++k) inv[i*D+k]=E[i*D+k]+vector[i]*vector[k]*factor;
        }
        loss-=gain[pick]-gain[0];
        ++count.swaps;
        return true;
    }
    void refresh() {
        double previous=loss;
        refit(true);
        loss=score(theta.data(),head.data());
        count.drift=std::max(count.drift,std::abs(loss-previous));
        require(count.drift<1.e-6);
    }
};
}

#define SAFE(body) try { body; return 0; } catch (...) { return -1; }
extern "C" {
void* make_engine() noexcept {
    try { return new Engine(); } catch (...) { return nullptr; }
}
void free_engine(Engine* e) noexcept { delete e; }

int add_rows(Engine* e, const double* x,int size, const double* y,int n) noexcept {
    SAFE(require(e && x && y && n>0 && n<=LIMIT && size==n*4*F); e->append(x,y,n))
}
int initialize(Engine* e,int direct,double* out,int size) noexcept {
    SAFE(require(e && out && size==D+1); e->init(direct!=0);
         std::copy(e->head.begin(),e->head.end(),out); out[D]=e->loss)
}
int gradient(Engine* e,const double* par,int size, double* grad,int grad_size,double* w,int nw) noexcept {
    SAFE(require(e && par && grad && w && nw==D+1 && (size==P || size==P+D) && grad_size==size);
         e->eval(par,size==P,grad,w,w+D))
}
int scan(Engine* e,const double* menu,int size,double target,double* out,int length) noexcept {
    SAFE(require(e && menu && size==U*M && out && length==P+D+1 && std::isfinite(target) &&
                 e->started && e->editing && !e->terminal && e->cursor<5*F);
         do {
             bool changed=e->step(menu);
             if (e->cursor%F==0) {
                 e->refresh();
                 break;
             }
             if(changed && e->loss<=target) break;
         } while(e->cursor<5*F);
         std::copy(e->theta.begin(),e->theta.end(),out);
         std::copy(e->head.begin(),e->head.end(),out+P);
         out[P+D]=e->loss)
}
// A decision is recorded only after a fresh forward and explicit objective check.
int verify(Engine* e,const double* p,int size,double* out,int n) noexcept {
    SAFE(require(e && p && out && size==P+D && n==2 && e->started && !e->terminal);
         e->forward(p);
         out[0]=e->score(p,p+P);
         Head normal;
         scipy_cblas_dgemv(ROW,TRANS,e->n(),D,1.,e->z.data(),D,e->err.data(),1,0.,normal.data(),1);
         out[1]=0.;
         for(int j=0;j<D;++j) out[1]=std::max(out[1],std::abs(normal[j]+RIDGE*p[P+j]));
         e->terminal=true)
}
int counters(Engine* e,double* x,int n) noexcept {
    SAFE(require(e && x && n==17);
         const auto& c=e->count;
         x[0]=c.forward; x[1]=c.backward; x[2]=c.sigmoid; x[3]=c.solves; x[4]=c.candidates;
         x[5]=c.active_visits; x[6]=c.refreshed; x[7]=c.swaps; x[8]=c.inverse; x[9]=c.ties;
         x[10]=c.drift; x[11]=0.; x[12]=0.; x[13]=e->cursor; x[14]=sizeof(Engine);
         x[15]=0.; x[16]=0.;
         for (auto v : {&e->base,&e->z,&e->y,&e->err,&e->context,&e->delta,&e->values})
             x[14]+=v->capacity()*sizeof(double);
         for(int j=0;j<F;++j) {
             x[11]+=e->buckets[j].size();
             x[14]+=e->buckets[j].capacity()*sizeof(Bucket);
             x[15]+=e->indexes[j].size();
             x[16]+=e->indexes[j].bucket_count();
             for(const auto& b:e->buckets[j]) {
                 x[12]+=b.rows.size();
                 x[14]+=b.rows.capacity()*sizeof(int);
             }
         })
}
// Readout on a frozen gate. Mixing different gates into this cache is prohibited.
int frozen_append(Engine* e,const double* p,int size,double* out,int length) noexcept {
    SAFE(require(e && p && out && size==P && length==D && !e->started && e->n()>e->summed);
         if (e->summed==0) std::copy_n(p,P,e->theta.data());
         else require(std::equal(p,p+P,e->theta.begin()));
         int n=e->n()-e->summed;
         Vec z(e->base.begin()+D*e->summed,e->base.end());
         for(int j=0;j<F;++j) for(const auto& a:e->buckets[j]) {
             if(a.rows.back()<e->summed) continue;
             double h=a.u[0]+sig(a.u.data(),p+j*U)*(a.u[3]-a.u[0]);
             for(auto it=std::lower_bound(a.rows.begin(),a.rows.end(),e->summed);it!=a.rows.end();++it)
                 z[(*it-e->summed)*D+j]=h;
         }
         moments(z.data(),e->y.data()+e->summed,n,D,e->cold.data(),e->cold_b.data(),e->summed!=0);
         e->summed=e->n();
         Square factor=e->cold;
         std::copy(e->cold_b.begin(),e->cold_b.end(),out);
         solve(factor.data(),out,D,false))
}
int linear_fit(const double* x,int size,const double* y,int n,double* out,int length) noexcept {
    SAFE(require(x && y && out && n>0 && n<=LIMIT && size==4*F*n &&
                 (length==D+1 || length==4*F+2 || length==6*F+2));
         int d=length-1;
         Vec z(n*d);
         for(int r=0;r<n;++r) {
             const double* a=x+4*F*r;
             if(d==D) std::copy_n(a+F,F,z.data()+r*d);
             else std::copy_n(a,4*F,z.data()+r*d);
             if(d==6*F+1) for(int j=0;j<F;++j) {
                 z[r*d+4*F+j]=a[j]*a[3*F+j];
                 z[r*d+5*F+j]=a[j]*a[F+j];
             }
             z[(r+1)*d-1]=1.;
         }
         Vec gram(d*d);
         Vec err(n);
         moments(z.data(),y,n,d,gram.data(),out,false);
         solve(gram.data(),out,d,false);
         out[d]=residual(z.data(),y,n,d,out,err.data()))
}
}
