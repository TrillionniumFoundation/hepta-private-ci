// One HX boundary per bit. Only the current quantized messages reach the decoder.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
inline double cubic(const double *p,double x){
    return ((p[0]*x+p[2])*x+p[4])*x+p[6];
}
constexpr int bits=7;
constexpr double A=.025, dt=.38, maxdrive=.65, gain=.65;
constexpr double base=-1.28, resolution=131072.;
struct Sender {
    double x=0,a,m=base;
    explicit Sender(double r):a(r){}
    double transmit(bool bit,const double *h,double c0,double p0,double *stats){
        const double goal=bit?A:-A;
        const double z=std::max(0.,x), y=z*1024.;
        if(!(y<32))return NAN;
        int i=int(y);
        double f=z-i/1024.;
        double c=cubic(h+i*8,f),p=cubic(h+i*8+1,f);
        double r=gain*(p-p0);
        double drift=-(x-.32)-.8*(c-c0)-r+a;
        double control=((goal-x)/dt-drift)/maxdrive;
        if(!(std::abs(control)<1))return NAN;
        stats[0]=std::max(stats[0],std::abs(control));
        stats[1]+=x>0 && !bit;
        x+=dt*(drift+maxdrive*std::tanh(std::atanh(control)));
        stats[2]=std::max(stats[2],std::abs(x-goal));
        a+=.152*(r-a);
        m=.35*m+2.6*(x-.32);
        return std::round(m*resolution)/resolution;
    }
};
extern "C" int communicate(const std::int64_t *in, std::uint64_t *out,
                             int n, int width, int depth, const double *table,
                             double c0, double p0, double *stats) {
    if(n<0 || width<1 || depth<1 || depth>8) return -3;
    const double r=gain*(1-p0);
    for(int i=0;i<n;i+=width){
        std::array<Sender,bits> s={Sender(r),Sender(r),Sender(r),Sender(r),
                                    Sender(r),Sender(r),Sender(r)};
        for(int j=i;j<std::min(i+width,n);++j){
            std::uint64_t code=0;
            for(int k=0;k<bits;++k) {
                double m=s[k].transmit((in[j]>>k)&1,table,c0,p0,stats);
                if(!std::isfinite(m))return -2;
                double x=m-base;
                for(int l=0;l<std::min(j-i+1,depth);++l) {
                    stats[3]=std::min(stats[3],std::abs(x));
                    bool b=x>0;
                    code|=std::uint64_t(b)<<(k+bits*l);
                    x=(x-(b?2.6*A:-2.6*A))/.35;
                }
            }
            out[j]=code;
        }
    }
    return 0;
}
