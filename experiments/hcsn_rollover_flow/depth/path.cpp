// One CPU thread. Input bits and the common disturbances are prepared outside timing.
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

constexpr int N=1024,BINS=8192,ROWS=4;
using Bits=std::array<unsigned char,N+1>;
using Path=std::array<double,N+1>;
using Batch=std::array<Path,ROWS>;
struct Channel{uint64_t drift;double read0,read1;};
struct Draw{Channel front,local;double input,reset,jitter;};
struct Pair{double x,y;};
struct Coeff{double a,b,c,d;};
struct Cubic{Coeff K,R;};
using Clock=std::chrono::steady_clock;
void check(bool ok,const char* what){if(!ok)throw std::runtime_error(what);}
Cubic pol[BINS];
double h0,Qstar,U;
void load_table(const char* file){
    std::ifstream f(file);
    f>>h0>>Qstar>>U;
    for(Cubic& c:pol){
        f>>c.K.a>>c.K.b>>c.K.c>>c.K.d>>c.R.a>>c.R.b>>c.R.c>>c.R.d;
    }
    check(bool(f),"table");
}
double eval(const Coeff& c,double t){return ((c.d*t+c.c)*t+c.b)*t+c.a;}
Pair rhs(Pair v,double a,double b){
    double z=(v.x+.5)*BINS;
    if(!(z>=0&&z<BINS))throw std::runtime_error("trajectory left table");
    int n=int(z);
    const Cubic& coeff=pol[n];
    double k=eval(coeff.K,z-n),r=eval(coeff.R,z-n);
    return {-k*(v.x-.05)-r+v.y+a,.03*(r-v.y)+b};
}
Pair shift(Pair x,Pair f,double dt){return{x.x+dt*f.x,x.y+dt*f.y};}
Pair advance(Pair v,double a,double b,double h){
    Pair u=rhs(v,a,b);
    Pair m=rhs(shift(v,u,h*.5),a,b);
    Pair n=rhs(shift(v,m,h*.5),a,b);
    Pair w=rhs(shift(v,n,h),a,b);
    return {v.x+h/6*(u.x+2*m.x+2*n.x+w.x),v.y+h/6*(u.y+2*m.y+2*n.y+w.y)};
}
enum Model {HX,LEAK,HARD,BIT};
uint64_t random64(uint64_t& state){
    uint64_t z=(state+=0x9e3779b97f4a7c15ULL);
    z=(z^(z>>30))*0xbf58476d1ce4e5b9ULL;
    z=(z^(z>>27))*0x94d049bb133111ebULL;
    return z^(z>>31);
}
double pm(uint64_t& state,double x){return (random64(state)>>63)?x:-x;}
struct Lane{
    std::array<Draw,N+1> noise;
    std::array<Bits,ROWS> bits;
    Lane(int trial,double amp){
        uint64_t state=0x2026121300000042ULL+trial;
        auto channel=[&](){return Channel{random64(state),pm(state,amp),pm(state,amp)};};
        for(int i=0;i<=N;i++){
            noise[i]={channel(),channel(),pm(state,.003),pm(state,.003),pm(state,.05)};
            unsigned bit=random64(state)>>63;
            for(int r=0;r<ROWS;r++)bits[r][i]=bit^((r>>(i?1:0))&1);
        }
    }
};
double decode(double x,double y){
    double t=(x*x+y*y)/(2*.017*.017);
    double a=t*t;
    double b=a*a;
    return b/(1+b);
}
double pulse(int bit,double err){return .010+.045*bit+err;}
double gate(double a,double b,const Draw& z,bool hard){
    double score=a+b-2*a*b-.5-z.jitter;
    double prob=hard?double(score>=0):1./(1.+std::exp(-20*score));
    return .010+.045*prob+z.reset;
}
struct Processor{
    Model kind;
    int steps;
    bool discrete;
    double exponent[31];
    int length[31];
    Processor(Model k,int n,bool q):kind(k),steps(n),discrete(q){
        for(int i=0;i<31;i++){
            length[i]=i<29?32:(i==29?31:16);
            exponent[i]=std::exp(-double(length[i]));
        }
    }
    double read(double x,double eta) const {
        double q=(Qstar+U*x)*(1.+eta);
        if(discrete){
            long n=std::lround((q-62.625)*32.);
            if(!(n>=0&&n<64)) throw std::runtime_error("6-bit overflow");
            q=62.625+n/32.;
        }
        return (q-Qstar)/U;
    }
    double transmit(double j,Channel c)const{
        Pair z{.05+j,h0};
        double err=0,x=0,y=0;
        for(int i=0;i<31;i++,c.drift>>=2){
            double fx=(c.drift&1)?1.e-5:-1.e-5;
            double fh=(c.drift&2)?1.75e-6:-1.75e-6;
            if(kind==HX){
                double dt=1./steps;
                for(int t=0;t<length[i]*steps;t++)z=advance(z,fx,fh,dt);
            }else{
                err=exponent[i]*err+(1.-exponent[i])*(fx+fh/.175);
            }
            if(i>=29){
                double value=kind==HX?std::expm1(z.x-.05):.04*(j+err-.010)/.045;
                if(i==29)x=read(value,c.read0);
                else y=read(value,c.read1);
            }
        }
        return kind==HARD?double(.5*(x+y)>.020):decode(x,y);
    }
    void compute(const Lane& l,Batch& paths) const {
        for(int row=0;row<ROWS;row++){
            auto& out=paths[row];
            const auto& bits=l.bits[row];
            if(kind==BIT){
                int v=bits[0];out[0]=v;
                for(int i=1;i<=N;i++){v^=bits[i];out[i]=v;}
                continue;
            }
            out[0]=pulse(bits[0],l.noise[0].input);
            for(int i=1;i<=N;i++){
                const Draw& z=l.noise[i];
                double a=transmit(out[i-1],z.front);
                double b=transmit(pulse(bits[i],z.input),z.local);
                out[i]=gate(a,b,z,kind==HARD);
            }
        }
    }
};
struct Measure{
    long prefix=0,end=0,violations=0;
    std::array<long,4> visits{};
    double low=0,high=1;
};
int bitof(double x){return x>.033;}
Measure measure(const Lane& lane,const Batch& paths,Model kind){
    Measure m;
    for(int r=0;r<ROWS;r++){
        int acc=lane.bits[r][0];
        for(int i=1;i<=N;i++){
            const int in=lane.bits[r][i];
            m.visits[2*acc+in]++;
            acc^=in;
            double y=paths[r][i];
            if(acc)m.high=std::min(m.high,y);else m.low=std::max(m.low,y);
            bool error=(bitof(y)!=acc);
            m.prefix+=error;
            if(kind!=BIT)m.violations+=acc?!(y>=.051&&y<=.059):!(y>=.006&&y<=.014);
            if(i==N)m.end+=error;
        }
    }
    return m;
}
// Replace the chosen two-input gate by a noisy one-input copy while running the
// actual remaining transducers. A bit-for-bit equal pulse and an identical
// suffix (same inputs, same disturbances) allow exact continuation by reuse.
void interventions(const Lane& lane,const Processor& cpu,const Batch& paths,int trial){
    std::array<long,N+1> changed{},target{},steps{};
    for(int r=0;r<ROWS;r++){
        Path locals{};
        for(int i=1;i<=N;i++){
            const Draw& z=lane.noise[i];
            locals[i]=cpu.transmit(pulse(lane.bits[r][i],z.input),z.local);
        }
        for(int i=1;i<=N;i++){
            const Draw& z=lane.noise[i];
            double y=gate(cpu.transmit(paths[r][i-1],z.front),0.,z,cpu.kind==HARD);
            int p=i;
            while(p<N){
                if(y==paths[r][p]){y=paths[r][N];break;}
                if(y==paths[r^1][p]){y=paths[r^1][N];break;}
                const Draw& w=lane.noise[++p];
                y=gate(cpu.transmit(y,w.front),locals[p],w,cpu.kind==HARD);
            }
            steps[i]+=p-i;
            int flipped=(bitof(y)!=bitof(paths[r][N]));
            changed[i]+=flipped;
            target[i]+=lane.bits[r][i];
            check(flipped==lane.bits[r][i],"wrong counterfactual response");
        }
    }
    for(int i=1;i<=N;i++){
        std::cout<<trial<<","<<i<<","<<changed[i]<<","<<target[i]<<","<<steps[i]<<"\n";
    }
}
void benchmark(const Lane& lane,const Processor& cpu,int trial,int loops){
    Batch out{};
    auto start=Clock::now();
    for(int it=0;it<loops;it++){
        cpu.compute(lane,out);
        // All methods deposit a full path for the same prefix-level diagnostics.
        asm volatile("" : : "g"(&out) : "memory");
    }
    double elapsed=std::chrono::duration<double>(Clock::now()-start).count()/loops;
    Measure m=measure(lane,out,cpu.kind);
    std::cout<<trial<<","<<int(cpu.kind)<<","<<cpu.steps<<","<<cpu.discrete<<","<<loops<<","<<elapsed
             <<","<<m.prefix<<","<<m.end<<","<<m.violations<<","<<m.low<<","<<m.high;
    for(long n:m.visits)std::cout<<","<<n;
    std::cout<<"\n"<<std::flush;
}
#ifndef DEPTH_COMPONENT
int main(int argc,char**argv){
    check(argc==8,"table, mode, first, count, substeps per unit, quantize, quote noise");
    std::cout<<std::setprecision(17);
    load_table(argv[1]);
    std::string mode=argv[2];
    int first=std::atoi(argv[3]),count=std::atoi(argv[4]),s=std::atoi(argv[5]),q=std::atoi(argv[6]);
    double eta=std::atof(argv[7]);
    for(int trial=first;trial<first+count;trial++){
        Lane lane(trial,eta);
        Processor hx(HX,s,q);
        if(mode=="ablate"){
            check(q==1,"merge test requires quantized readings");
            Batch out{};
            hx.compute(lane,out);
            interventions(lane,hx,out,trial);
        }else if(mode=="bench"){
            for(int i=0;i<4;i++){
                Model m=Model((i+trial)%4);
                benchmark(lane,Processor(m,s,q),trial,m==HX?1:m==BIT?4096:32);
            }
        }else if(mode=="hx")benchmark(lane,hx,trial,1);
        else throw std::runtime_error("unknown mode");
    }
}
#endif
