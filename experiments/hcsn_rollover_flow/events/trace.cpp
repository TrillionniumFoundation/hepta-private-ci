// One-step linearization of RK4 and cubic Hermite dense output.
// No differentiation through detection, root iteration or table indices.
#include <algorithm>
#include <array>
#include <cmath>
#include <vector>
#include <stdexcept>
using namespace std;
namespace {
constexpr int N=4, K=11, M=N+K;
using Vec = array<double,M>;
struct D {
    double v;
    Vec d{};
    D(double a=0.):v(a){}
    static D unit(double a,int k){D y(a); y.d[k]=1.; return y;}
};
D operator+(D a,const D& b){
    a.v+=b.v;
    for(int j=0;j<M;j++)a.d[j]+=b.d[j];
    return a;
}
D operator-(D a,const D& b){
    a.v-=b.v;
    for(int j=0;j<M;j++)a.d[j]-=b.d[j];
    return a;
}
D operator*(D a,const D& b){
    for(int j=0;j<M;j++)a.d[j]=a.d[j]*b.v+a.v*b.d[j];
    a.v*=b.v;
    return a;
}
D quote(D x){
    for(auto &a:x.d)a*=exp(x.v);
    x.v=expm1(x.v);
    return x;
}
using Z=array<D,N>;
using Param=array<D,K>;
enum { AMP, WIDTH, AB, BA, DA, DB, EA, EB, RA, RB, TH };
struct Model {
    const double *table;
    Param p;
    int index(double s)const{
        double t=(s+.05+8.)*256;
        if(!(t>=0. && t<4096.)) throw runtime_error("outside quotation table");
        return int(t);
    }
    pair<D,D> field(D s)const{
        int i=index(s.v);
        const auto* a=table+8*i;
        D x=(s+.05+8.)*256.-double(i);
        auto poly=[&](const double* c){return c[0]+x*(c[1]+x*(c[2]+x*c[3]));};
        return {s*poly(a),1.5*poly(a+4)};
    }
    Z rhs(const Z&z,bool on)const{
        auto [c,r]=field(z[0]); auto [k,q]=field(z[2]);
        D l=p[RA]*r-z[1],m=p[RB]*q-z[3];
        return {p[DA]*((on?p[AMP]:D(0))+p[BA]*quote(z[2])-c-l),p[EA]*l,
                p[DB]*(p[AB]*quote(z[0])-k-m),p[EB]*m};
    }
    Z initial()const{
        D r=field(0.).second;
        return {0.,p[RA]*r,0.,p[RB]*r};
    }
};
Z moveby(const Z&x,const Z&k,D t){
    Z y;
    for(int j=0;j<N;j++)y[j]=x[j]+t*k[j];
    return y;
}
Z advance(const Model&model,const Z&z,const Z&a,D h,bool on){
    auto b=model.rhs(moveby(z,a,h*.5),on);
    auto c=model.rhs(moveby(z,b,h*.5),on);
    auto d=model.rhs(moveby(z,c,h),on);
    Z y;
    for(int j=0;j<N;j++)y[j]=z[j]+h*(1./6.)*(a[j]+2.*(b[j]+c[j])+d[j]);
    return y;
}
Z dense(const Z&z,const Z&y,const Z&a,const Z&b,D h,double t){
    Z r;
    for(int i=0;i<N;i++) r[i]=z[i]*((1-t)*(1-t)*(1+2*t))+y[i]*(t*t*(3-2*t))
            +h*(a[i]*(t*(1-t)*(1-t))+b[i]*(t*t*(t-1)));
    return r;
}
// Split the cubic at all its interior stationary points. Intervals are (left,right].
struct Cubic {
    double c0,c1,c2,c3;
    double value(double t)const{return c0+t*(c1+t*(c2+t*c3));}
    double derivative(double t)const{return c1+t*(2*c2+t*3*c3);}
    vector<double> roots()const{
        double x[]={0.,1.,0.,0.};
        int n=2;
        auto add=[&](double t){if(t>0.&&t<1.)x[n++]=t;};
        double a=3*c3,b=2*c2,c=c1,d=b*b-4*a*c;
        if(a==0.){if(b!=0.)add(-c/b);}
        else if(d>=0.){
            double q=-.5*(b+copysign(sqrt(d),b));
            add(q/a); if(q!=0.)add(c/q);
        }
        sort(x,x+n);
        vector<double> out;
        for(int j=1;j<n;j++){
            double l=x[j-1],r=x[j],vl=value(l),vr=value(r);
            if(l==r)continue;
            if(vr==0.){out.push_back(r);continue;}
            if(vl==0.||(vl>0.)==(vr>0.))continue;
            for(int i=0;i<55;i++){
                double m=.5*(l+r);
                if((value(m)>0.)==(vl>0.))l=m;else r=m;
            }
            out.push_back(.5*(l+r));
        }
        return out;
    }
};
using J=array<Vec,N>;
J jac(const Z& y){
    J r;for(int i=0;i<N;i++)r[i]=y[i].d;return r;
}
Vec forward(const Vec&local,const J&prior){
    Vec v=local;
    for(int k=N;k<M;k++)for(int j=0;j<N;j++)v[k]+=local[j]*prior[j][k];
    return v;
}
Vec reverse(Vec v,const vector<J>&tape){
    for(auto it=tape.rbegin();it!=tape.rend();++it){
        Vec next=v;
        for(int k=0;k<M;k++){
            if(k<N)next[k]=0.;
            for(int j=0;j<N;j++)next[k]+=v[j]*(*it)[j][k];
        }
        v=next;
    }
    return v;
}
constexpr int L=6+4*K;
int run(const Model&m,int divs,bool grad,double *out){
    // The pulse duration is variable; divide it into divs pieces. All subsequent
    // steps are fixed in local time t-width. Tape starts with the initial state.
    double dt=1./divs;
    auto state=m.initial();
    vector<J> tape;
    J S=jac(state),fixed=S;
    if(grad){tape.reserve(400*divs);tape.push_back(S);}
    int n=0,cells=0;
    for(int step=0;step<400*divs;step++){
        bool on=step<divs;
        D h=on?m.p[WIDTH]*dt:D(dt);
        Z z;
        for(int j=0;j<N;j++)z[j]=D::unit(state[j].v,j);
        auto a=m.rhs(z,on);
        if(step==divs){
            // Independent fixed-time variational convention. Compute the
            // saltation of the pulse-width column and omit the clock shift.
            fixed=S;
            auto left=m.rhs(z,true);
            for(int j=0;j<N;j++)fixed[j][N+WIDTH]=left[j].v-a[j].v;
        }
        auto y=advance(m,z,a,h,on);
        auto b=m.rhs(y,on);
        for(int j:{0,2})cells+=abs(m.index(z[j].v)-m.index(y[j].v));
        double v=y[2].v-z[2].v,l=h.v*a[2].v,r=h.v*b[2].v;
        Cubic poly{z[2].v+m.p[TH].v,l,3*v-2*l-r,l+r-2*v};
        for(double t:poly.roots()){
            if(on)throw runtime_error("pre-switch event");
            auto p=dense(z,y,a,b,h,t);
            double *u=out+n*L;
            double speed=poly.derivative(t)/dt,exact=m.rhs(p,false)[2].v;
            if(abs(speed)<1.e-8||speed*exact<=0.)throw runtime_error("nontransverse event");
            u[0]=m.p[WIDTH].v+dt*(step-divs+t);
            u[1]=speed;u[2]=exact;u[3]=p[2].v+m.p[TH].v;u[4]=cells;u[5]=t;
            if(grad){
                auto guard=p[2]+m.p[TH];
                auto tangent=forward(guard.d,S);
                auto shifted=forward(guard.d,fixed);
                auto adj=reverse(guard.d,tape);
                for(int j=0;j<K;j++){
                    double clock=j==WIDTH?1.:0.;
                    u[6+j]=clock-tangent[N+j]/speed;
                    u[6+K+j]=clock-adj[N+j]/speed;
                    u[6+2*K+j]=-shifted[N+j]/exact;
                    u[6+3*K+j]=clock-tangent[N+j]/exact;
                }
            }
            if(++n==6)return n;
        }
        if(grad){
            auto A=jac(y);
            for(int j=0;j<N;j++){
                A[j]=forward(A[j],S);
            }
            S=A;
            if(!on){
                J U;
                for(int j=0;j<N;j++)U[j]=forward(y[j].d,fixed);
                fixed=U;
            }
            tape.push_back(jac(y));
        }
        state=y;
    }
    return n;
}
}
extern "C" int trace(const double *table,const double *params,int divs,int grad,double *out){
    try{
        Model m{table,{}};
        for(int k=0;k<K;k++)m.p[k]=D::unit(params[k],N+k);
        return run(m,divs,grad,out);
    }catch(...){return -1;}
}
