// Two absolute quotes per hop. A physical read comes from the first implicit step.
#include <array>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <stdexcept>
#include <vector>

using Input=std::array<double,1024>;
using Result=std::array<double,4>;
double table[4096*8],rest;
constexpr double delta=.45, slow=1./1.00675;
struct Eq { double value, derivative; };

inline Eq eval(double s) {
    const double t=(s*.5+8.05)*256;
    if(!(t>=0 && t<4096)) throw std::runtime_error("table");
    int i=int(t);
    double x=t-i;
    const double *a=table+8*i;
    double k=a[0]+x*(a[1]+x*(a[2]+x*a[3]));
    double r=1.5*(a[4]+x*(a[5]+x*(a[6]+x*a[7])));
    double dk=256*(a[1]+x*(2*a[2]+3*x*a[3]));
    double dr=384*(a[5]+x*(2*a[6]+3*x*a[7]));
    return {s/delta+.5*s*k+slow*(r-rest),1/delta+.5*(k+.5*s*dk+slow*dr)};
}

inline double send(double u, bool correction=false) {
    double s=u*delta;
    for(int j=0;j<10;++j) {
        Eq f=eval(s);
        double residual=f.value-u;
        if(std::abs(residual)<=5.e-16) {
            double y=std::expm1(s);
            if(correction ? std::abs(y)>.04 : !(y>-.23 && y<=1.e-15))
                throw std::runtime_error("quote");
            return y;
        }
        s-=residual/f.derivative;
    }
    throw std::runtime_error("convergence");
}
inline double wire(double y,int mode) {
    if(mode==32)return double(float(y));
    if(mode==0)return y;
    if(mode==1)return y+1.e-13;
    double n=double((1u<<mode)-1)*4.;
    return std::round(y*n)/n;
}
inline double recover(double raw){return eval(std::log1p(raw)).value;}
// All three messages on the link are actual quantized quotes. The correction
// is computed at the sender from the locally observed quotes and the two codes.
inline double corrected(double a,double b,bool noisy) {
    const double e=noisy?1.e-13:0.;
    a+=e;
    b+=e;
    double x=wire(std::clamp(a,-.25,0.),4);
    double y=wire(std::clamp(b,-.25,0.),4);
    double coarse=recover(x)+recover(y);
    double residual=recover(a)+recover(b)-coarse;
    if(std::abs(residual)>.067)throw std::runtime_error("residual");
    double small=send(residual,true)+e;
    constexpr double levels=4294967295.;
    double decoded=.08*(std::round((small+.04)*levels/.08)/levels)-.04;
    return coarse+recover(decoded);
}
Result chain(const Input& row, double scale, int mode) {
    double z=0,peak=0,split=0,error=0;
    for(double u:row) {
        double v=z+u;
        double p=-.5+scale*v;
        if(!(p>=-.52 && p<=-.48))throw std::runtime_error("drive band");
        peak=std::max(peak,std::abs(p+.5));
        double t=std::clamp(.5+25*v,0.,1.);
        double w=t*t*(3-2*t);
        split+=(t>0 && t<1);
        double first=send(p*w),second=send(p*(1-w));
        if(mode==40 || mode==41)
            z=(.5+corrected(first,second,mode==41))/scale;
        else
            z=(.5+recover(wire(first,mode))+recover(wire(second,mode)))/scale;
        error=std::max(error,std::abs(z-v));
    }
    return {z,peak,split,error};
}

int main() {
    if(fread(table,8,4096*8,stdin)!=4096*8)return 1;
    rest=0.;
    rest=eval(0.).value/slow;
    double scale;
    if(fread(&scale,8,1,stdin)!=1 || !(scale>0))return 2;
    Input row;
    std::vector<Input> rows;
    while(fread(row.data(),8,row.size(),stdin)==row.size())rows.push_back(row);
    if(rows.empty() || rows.size()>4096)return 3;
    constexpr int modes[]={0,1,32,20,24,40,41};
    std::vector<std::array<Result,7>> out(rows.size());
    #pragma omp parallel for schedule(dynamic,8)
    for(int n=0;n<int(rows.size());++n)for(int k=0;k<7;++k)out[n][k]=chain(rows[n],scale,modes[k]);
    if(fwrite(out.data(),sizeof(out[0]),out.size(),stdout)!=out.size())return 4;
    return 0;
}
