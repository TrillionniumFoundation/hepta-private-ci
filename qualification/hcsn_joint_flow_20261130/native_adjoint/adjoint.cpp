#include "native.cpp"

namespace {
double pdf(double z){return std::exp(-.5*z*z)/std::sqrt(2.*3.14159265358979323846);}
struct Adjoint {
    Vec p;double r=0.,wall=0.;
    explicit Adjoint(int n):p(n,0.){}
};
struct Frame {
    State first,second;Port h1,h2;double d1,w1,d2,w2;
    Frame(const State& a,const State& b):first(a),second(b){}
};
struct ReverseWorkspace {
    Workspace& base;
    Vec u,ub,ubrev,a,da,b,db,ma,md,mb,bd;
    explicit ReverseWorkspace(Workspace& ctx):base(ctx),u(ctx.n),ub(ctx.n),ubrev(ctx.n),
        a(2*ctx.n-1),da(2*ctx.n-1),b(2*ctx.n-1),db(2*ctx.n-1),
        ma(ctx.n),md(ctx.n),mb(ctx.n),bd(ctx.n){}
    std::array<double,2> step(const State& st,const Port& port,double drive,double wall,const double* gain,
                              const Port& external,Adjoint& post,double* gradient) {
        Workspace& c=base;const int n=c.n;
        const double mu=mu0+gain[0]*drive+gain[1]*(c.e[c.reset]-st.equity)+gain[2]*(c.q[c.reset]-st.put);
        const double jump=wall-st.logwall,h=c.g[1]-c.g[0],m=mu*dt;
        const double alpha=std::max(0.,-2*mu*h/(sigma*sigma)),hw=h/(2*width);
        const double edge0=(c.g[0]+c.g[1])/2,edgeN=(c.g[n-1]+c.g[n-2])/2,ew=std::exp(wall)/scale;
        const double d_hit=post.r+external[0];
        double d_wall=post.wall+external[2]/(2*wall_gain)+external[3]*port[3]+external[4]*port[4];
        for(int j=0;j<n;++j){
            u[j]=post.p[j]+external[1]*c.g[j]/.56+ew*(external[3]*c.e[j]+external[4]*c.q[j]);
            ub[j]=(j==0||j==n-1)?0.:u[j];
            ubrev[n-1-j]=ub[j]*std::exp(-alpha*j);
        }
        const double d_rest=u[c.reset];
        // Convolution kernels for the transpose. Main offset reverses;
        // reflected offset keeps its sign and uses the exponential balance.
        for(int k=0;k<2*n-1;++k){
            double z=((n-1-k)*h+jump-m)/width;
            a[k]=cdf(-std::abs(z)+hw)-cdf(-std::abs(z)-hw);
            da[k]=(pdf(z+hw)-pdf(z-hw))/width;
            z=(k*h+2*c.g[0]-jump-m)/width;
            const double balance=std::exp(alpha*k);
            b[k]=(cdf(-std::abs(z)+hw)-cdf(-std::abs(z)-hw))*balance;
            db[k]=(pdf(z+hw)-pdf(z-hw))*balance/width;
        }
        c.convolve(ub,a,ma);c.convolve(ub,da,md);
        c.convolve(ubrev,b,mb);c.convolve(ubrev,db,bd);
        double d_mu=0.,d_jump=0.;
        for(int i=0;i<n;++i){
            const double x=c.g[i]-jump;
            if(x<=0.){post.p[i]=d_hit;continue;}
            const double mirror=std::exp(-2*mu*x/(sigma*sigma));
            const double balance=mirror*std::exp(-alpha*i);
            const double f0=cdf((-x-m)/width),im=mirror*cdf((-x+m)/width);
            const double f=f0+im;
            const double fm=-2*x*im/(sigma*sigma);
            const double fj=2*pdf((-x-m)/width)/width+2*mu*im/(sigma*sigma);
            double main=ma[i],dm=md[i],image=mb[i]*balance,di=bd[i]*balance;
            // Reinsert the first [0,edge0] and last [edgeN,infinity) bins.
            auto edge=[&](double lo,double hi,double value){
                const double l1=(lo-x-m)/width,h1=(hi-x-m)/width;
                const double l2=(lo+x-m)/width,h2=(hi+x-m)/width;
                main+=value*interval(l1,h1);
                dm+=value*(pdf(h1)-pdf(l1))/width;
                image+=value*mirror*interval(l2,h2);
                di+=value*mirror*(pdf(h2)-pdf(l2))/width;
            };
            edge(0.,edge0,u[0]);edge(edgeN,std::numeric_limits<double>::infinity(),u[n-1]);
            post.p[i]=main-image+d_hit*f;
            d_mu+=st.p[i]*(-dt*dm+2*x*image/(sigma*sigma)+dt*di+d_hit*fm);
            d_jump+=st.p[i]*(dm-2*mu*image/(sigma*sigma)+di+d_hit*fj);
        }
        const double oldscale=std::exp(st.logwall);
        for(int i=0;i<n;++i)post.p[i]-=d_mu*oldscale*(gain[1]*c.e[i]+gain[2]*c.q[i]);
        post.wall=-d_jump-d_mu*(gain[1]*st.equity+gain[2]*st.put);post.r=d_rest;
        gradient[0]+=d_mu*drive;gradient[1]+=d_mu*(c.e[c.reset]-st.equity);
        gradient[2]+=d_mu*(c.q[c.reset]-st.put);
        return {d_mu*gain[0],d_wall+d_jump};
    }
    void run(const double* input,int rows,int dims,const double* gains,const double* output_v,
             double* input_gradient,double* gains_gradient){
        Workspace& c=base;
        std::fill(input_gradient,input_gradient+static_cast<size_t>(rows)*20*dims,0.);
        std::fill(gains_gradient,gains_gradient+6,0.);
        for(int i=0;i<rows;++i)for(int j=0;j<dims;++j){
            State s1(c.n,c.reset,c.e[c.reset],c.q[c.reset]),s2=s1;
            std::vector<Frame> tape;tape.reserve(20);
            for(int t=0;t<20;++t){
                tape.emplace_back(s1,s2);auto& f=tape.back();
                size_t pos=(static_cast<size_t>(i)*20+t)*dims;
                f.d1=std::tanh(input[pos+j]);
                double driver=dims>1?std::tanh(input[pos+(j+1)%dims]):(t?std::tanh(input[pos-1]):0.);
                f.w1=wall_gain*driver;f.h1=c.step(s1,f.d1,f.w1,gains);
                const auto& h=f.h1;
                f.d2=std::tanh(2*(h[0]-.1)+h[1]-.45+h[3]-h[4]);
                f.w2=wall_gain*std::tanh(.75*(2*h[2]-1)+h[0]-.1);
                f.h2=c.step(s2,f.d2,f.w2,gains+3);
            }
            Adjoint v1(c.n),v2(c.n);
            for(int t=19;t>=0;--t){
                const Frame& f=tape[t];
                size_t offset=((static_cast<size_t>(i)*4+t/5)*dims+j)*5;Port ext;
                for(int z=0;z<5;++z)ext[z]=output_v[offset+z]/5;
                auto incoming=step(f.second,f.h2,f.d2,f.w2,gains+3,ext,v2,gains_gradient+3);
                double du=incoming[0]*(1-f.d2*f.d2),b=f.w2/wall_gain;
                double dw=incoming[1]*wall_gain*(1-b*b);
                Port local{2*du+dw,du,1.5*dw,du,-du};
                incoming=step(f.first,f.h1,f.d1,f.w1,gains,local,v1,gains_gradient);
                size_t pos=(static_cast<size_t>(i)*20+t)*dims;
                input_gradient[pos+j]+=incoming[0]*(1-f.d1*f.d1);
                if(dims>1||t>0){
                    size_t other=dims>1?pos+(j+1)%dims:pos-1;
                    double u=f.w1/wall_gain;
                    input_gradient[other]+=incoming[1]*wall_gain*(1-u*u);
                }
            }
        }
    }
};
}
extern "C" int hepta_vjp(void* handle,const double* x,int rows,int dims,const double* gain,
                         const double* v,double* dx,double* dg){
    if(!handle||!x||!gain||!v||!dx||!dg||rows<0||dims<1)return 1;
    try{
        ReverseWorkspace rev(*static_cast<Workspace*>(handle));
        rev.run(x,rows,dims,gain,v,dx,dg);
        for(int i=0;i<6;++i)if(!std::isfinite(dg[i]))return 2;
        return 0;
    }catch(...){return 2;}
}
