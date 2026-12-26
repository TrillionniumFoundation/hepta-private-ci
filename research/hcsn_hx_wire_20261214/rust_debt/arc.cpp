// Independent native backend for the same little-endian FP64 research protocol.
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <numeric>
#include <stdexcept>
#include <string>
#include <vector>
using Real=double;
using Vec=std::vector<Real>;
constexpr int H=16, K=10, OUT=1456, BIAS=1776, N=1786;
using Row=std::array<Real,H>;
using Logits=std::array<Real,K>;
struct Layer {
    int offset,d;
    constexpr int b() const { return offset+d*H; }
    constexpr int w() const { return b()+H; }
};
constexpr Layer audio{0,16},digits{528,8},upper{928,16};
static_assert(audio.w()+H*H==digits.offset && digits.w()+H*H==upper.offset);
static_assert(upper.w()+H*H==OUT && OUT+2*H*K==BIAS && BIAS+K==N);

void require(bool ok) { if(!ok) throw std::invalid_argument("invalid HX data or state"); }
Vec read(const char *path) {
    std::ifstream f(path,std::ios::binary|std::ios::ate);
    require(bool(f));
    const auto size=static_cast<std::int64_t>(f.tellg());
    require(size>0 && size%8==0);
    Vec x(size/8);
    f.seekg(0);
    require(bool(f.read(reinterpret_cast<char *>(x.data()),size)));
    for(auto a:x) require(std::isfinite(a));
    return x;
}
template<class T> void append(Vec &v,const T& y) { v.insert(v.end(),y.begin(),y.end()); }
Real mix(Real a,Real b,Real m) { return .5*(a+b)+.5*(a-b)*m; }
struct Contract {
    const Vec &t;
    Real barrier(Real m) const { return t[0]+t[1]*m; }
    Real decode(Real b) const { return (b-t[0])/t[1]; }
    std::array<Real,5> channel(Real x,Real m) const {
        require(std::isfinite(x)&&x<=5.&&std::abs(m)<=1.);
        const Real z=std::max(0.,x);
        const int j=std::min(5119,static_cast<int>(z*1024.));
        const Real u=z-j/1024.;
        Real val[3],der[3];
        for(int a=0;a<3;a++) {
            const Real *q=t.data()+8+12*j+4*a;
            val[a]=((q[0]*u+q[1])*u+q[2])*u+q[3];
            der[a]=(3.*q[0]*u+2.*q[1])*u+q[2];
        }
        const Real b=barrier(m),e=mix(val[0],val[1],m),den=b+e;
        return {e/den,val[2],b*mix(der[0],der[1],m)/(den*den),der[2],
                (.5*b*(val[0]-val[1])-e*t[1])/(den*den)};
    }
};
struct Cache { Row prev{}, v{}, s{}, cx{}, rx{}, cm{}; };
struct State {
    Row m{},x{},a{};
    int down=0;
    State() { x.fill(.32); }
    Row step(const Real *input,const Vec& p,Layer l,const Contract& c,Cache& tape) {
        tape.prev=m;
        Row wire{};
        for(int j=0;j<H;j++) {
            Real u=0.,f=0.;
            for(int i=0;i<l.d;i++) u+=input[i]*p[l.offset+i*H+j];
            for(int i=0;i<H;i++) f+=tape.prev[i]*p[l.w()+i*H+j];
            Real v=std::tanh(u+p[l.b()+j]+f);
            auto y=c.channel(x[j],tape.prev[j]);
            Real regen=.65*(y[1]-c.t[3]);
            Real next=x[j]+.38*(-(x[j]-.32)-.8*(y[0]-c.t[2])-regen+a[j]+.45*v);
            a[j]+=.152*(regen-a[j]);
            Real s=std::tanh(4.*(next-.32));
            m[j]=.35*tape.prev[j]+.65*s;
            down+=(x[j]>0. && next<=0.);
            x[j]=next;
            wire[j]=c.barrier(m[j]);
            tape.v[j]=v; tape.s[j]=s; tape.cx[j]=y[2]; tape.rx[j]=y[3]; tape.cm[j]=y[4];
        }
        return wire;
    }
};
struct Frame { Cache lo{}, hi{}; Row first{}, second{}; };
struct Stream {
    const Vec& p;
    const Contract& c;
    Layer domain;
    State a{},b{};
    int n=0;
    Row sum{},last{};
    Frame step(const Real *x,bool mute=false) {
        Frame f;
        f.first=a.step(x,p,domain,c,f.lo);
        Row received{};
        if(!mute) for(int j=0;j<H;j++) received[j]=c.decode(f.first[j]);
        f.second=b.step(received.data(),p,upper,c,f.hi);
        for(int j=0;j<H;j++) { last[j]=c.decode(f.second[j]); sum[j]+=last[j]; }
        ++n;
        return f;
    }
    Logits score() const {
        require(n>0);
        Logits z{};
        for(int k=0;k<K;k++) {
            for(int i=0;i<H;i++) z[k]+=sum[i]/n*p[OUT+i*K+k];
            for(int i=0;i<H;i++) z[k]+=last[i]*p[OUT+(i+H)*K+k];
            z[k]+=p[BIAS+k];
        }
        return z;
    }
};

struct Adjoint {
    Row m{},a{},x{};
    Row back(Layer l,const Vec& p,const Real *input,const Cache& s,const Row& up,Vec& g) {
        Row du{},dx{};
        for(int j=0;j<H;j++) {
            Real dm=m[j]+up[j];
            Real z=x[j]+2.6*(1.-s.s[j]*s.s[j])*dm;
            du[j]=.171*(1.-s.v[j]*s.v[j])*z;
            m[j]=.35*dm-.38*.8*s.cm[j]*z;
            x[j]=z*(1.-.38*(1.+.8*s.cx[j]+.65*s.rx[j]))+a[j]*.152*.65*s.rx[j];
            a[j]=.38*z+.848*a[j];
            g[l.b()+j]+=du[j];
        }
        for(int i=0;i<H;i++) for(int j=0;j<H;j++) {
            const int id=l.w()+i*H+j;
            m[i]+=p[id]*du[j];
            g[id]+=s.prev[i]*du[j];
        }
        for(int i=0;i<l.d;i++) for(int j=0;j<H;j++) {
            const int id=l.offset+i*H+j;
            dx[i]+=p[id]*du[j];
            g[id]+=input[i]*du[j];
        }
        return dx;
    }
};

void train(const Vec& p,const Contract& c,Layer l,const Real *x,int t,int target,
           Real scale,Vec& g,bool record,Vec& out) {
    std::vector<Frame> tape;
    tape.reserve(t);
    Stream s{p,c,l};
    for(int i=0;i<t;i++) tape.push_back(s.step(x+i*l.d));
    Logits z=s.score();
    const Real peak=*std::max_element(z.begin(),z.end());
    Real denom=0.;
    for(auto& b:z) { b=std::exp(b-peak); denom+=b; }
    Row avg{},last{};
    for(int k=0;k<K;k++) {
        const Real dz=scale*(z[k]/denom-(k==target));
        g[BIAS+k]+=dz;
        for(int j=0;j<H;j++) {
            const int i=OUT+j*K+k;
            g[i]+=s.sum[j]*dz/t;
            g[i+H*K]+=s.last[j]*dz;
            avg[j]+=dz*p[i]/t;
            last[j]+=dz*p[i+H*K];
        }
    }
    Adjoint hi,lo;
    const auto pos=out.size();
    if(record) out.resize(pos+t*(l.d+H));
    for(int i=t-1;i>=0;i--) {
        Row up=avg,received{},db{};
        const auto& f=tape[i];
        if(i+1==t) for(int j=0;j<H;j++) up[j]+=last[j];
        for(int j=0;j<H;j++) received[j]=c.decode(f.first[j]);
        Row dm=hi.back(upper,p,received.data(),f.hi,up,g);
        for(int j=0;j<H;j++) { db[j]=dm[j]/c.t[1]; dm[j]=db[j]*c.t[1]; }
        const Row dx=lo.back(l,p,x+i*l.d,f.lo,dm,g);
        if(record) {
            Real *dst=out.data()+pos+i*(l.d+H);
            std::copy_n(dx.begin(),l.d,dst);
            std::copy(db.begin(),db.end(),dst+l.d);
        }
    }
}

void step(Vec &p,Vec &mom,Vec &vel,const Vec& g,int index) {
    const Real rate=.005/(1.-std::pow(.9,index));
    const Real norm=1.-std::pow(.999,index);
    for(int i=0;i<N;i++) {
        mom[i]=.9*mom[i]+.1*g[i];
        vel[i]=.999*vel[i]+.001*g[i]*g[i];
        p[i]-=rate*mom[i]/(std::sqrt(vel[i]/norm)+1e-8);
        require(std::isfinite(p[i]));
    }
}
#include "edit.hpp"
Vec execute(const std::string &mode,const Contract& c,Vec p,const Vec& data) {
    require(c.t.size()==8+5120*12 && c.t[0]>c.t[1] && c.t[1]>0.);
    require(p.size()==N);
    Vec out;
    if(mode=="edit") return edit(p,data);
    if(mode=="probe") {
        require(data.size()%2==0);
        for(size_t k=0;k<data.size();k+=2) {
            const Real m=data[k+1],b=c.barrier(m);
            out.push_back(b);
            out.push_back(mix(c.t[4],c.t[5],m));
            out.push_back(mix(c.t[6],c.t[7],m)/b);
            append(out,c.channel(data[k],m));
        }
        return out;
    }
    require(mode=="step" || mode=="fit" || mode=="eval");
    size_t at=0;
    auto count=[&]() {
        Real a=data.at(at++);
        require(a>=0. && a<=10000000. && std::floor(a)==a);
        return static_cast<int>(a);
    };
    const int batches=count();
    require(batches>0 && (mode=="fit"||batches==1));
    Vec mom(N),vel(N);
    for(int index=1;index<=batches;index++) {
        Vec g(N);
        for(Layer l:{audio,digits}) {
            const int n=count(), t=count();
            require(n>0 && t>0);
            for(int r=0;r<n;r++) {
                const int target=count();
                require(target<K && at+t*l.d<=data.size());
                const Real *x=data.data()+at;
                at+=t*l.d;
                if(mode=="eval") {
                    Stream s{p,c,l},muted{p,c,l};
                    for(int j=0;j<t;j++) {
                        Frame f=s.step(x+j*l.d);
                        append(out,f.first); append(out,f.second);
                        muted.step(x+j*l.d,true);
                    }
                    append(out,s.score()); append(out,muted.score());
                    out.push_back(s.a.down); out.push_back(s.b.down);
                } else train(p,c,l,x,t,target,.5/n,g,mode=="step",out);
            }
        }
        if(mode=="step") append(out,g);
        if(mode!="eval") step(p,mom,vel,g,index);
    }
    require(at==data.size());
    if(mode!="eval") append(out,p);
    return out;
}
int main(int argc,char **argv) {
    try {
        require(argc==5 && sizeof(Real)==8);
        const std::uint16_t one=1;
        require(*reinterpret_cast<const unsigned char*>(&one)==1);
        auto table=read(argv[2]);
        Vec vals=execute(argv[1],Contract{table},read(argv[3]),read(argv[4]));
        for(double x:vals) require(std::isfinite(x));
        std::cout.write(reinterpret_cast<const char*>(vals.data()),vals.size()*8);
        return std::cout ? 0 : 1;
    } catch(const std::exception& e) {
        std::cerr<<e.what()<<'\n'; return 1;
    }
}
