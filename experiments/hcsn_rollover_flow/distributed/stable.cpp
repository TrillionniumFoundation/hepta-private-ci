// Same binary protocol as distributed/replay.cpp. No input rounding onto -.5.
// Build: g++ -std=c++17 -O3 -ffp-contract=off -fopenmp distributed/stable.cpp -o /tmp/stable
// Smoke from research root:
// python -B -c 'from implicit.cell import TABLE; import sys; sys.stdout.buffer.write(TABLE.tobytes())' | /tmp/stable --smoke
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <limits>
#include <stdexcept>
#include <utility>
#include <vector>

static double table[4096*8];

namespace distributed_stable {
using Wide = __float128;  // setup and independent reference only; gcc arithmetic, no quadmath
constexpr int ticks=120, count=1024;
constexpr Wide A=Wide(9)/40, MU=Wide(900)/4027, NU=Wide(54)/4027;
constexpr Wide anchor=Wide(4235048770716011LL)/100000000000000000LL;
constexpr Wide slope[2]={-Wide(1000000000000000LL)/362498667478041LL,
                          Wide(1000000000000000000LL)/1970726794512018LL};
constexpr Wide base[2]={0,-Wide(1)/2};
constexpr double mu=double(MU), nu=double(NU);
inline Wide mag(Wide z) { return z<0?-z:z; }
template<class T> inline T square(T a){return a*a;}
template<class T> inline T fourth(T a){return square(square(a));}

struct Eval {
    Wide c,r,c1,c2,c3,c4,r1,r2,r3,edge;
};
// Exact polynomial coefficients in powers of the displacement from m.
// On a single Hermite cell r has degree 3, C=m*K has degree 4.
Eval evaluate(Wide m) {
    Wide t=(m+Wide(161)/20)*256;
    if(!(t>=0 && t<=4096)) throw std::runtime_error("outside table");
    int i=std::min(int(t),4095);
    Wide x=t-i;
    const double* v=table+8*i;
    Wide k=v[0]+x*(v[1]+x*(v[2]+x*v[3]));
    Wide k1=256*(v[1]+x*(2*Wide(v[2])+3*x*v[3]));
    Wide k2=65536*(v[2]+3*x*v[3]), k3=16777216*Wide(v[3]);
    Wide r=Wide(1.5)*(v[4]+x*(v[5]+x*(v[6]+x*v[7])));
    Wide r1=384*(v[5]+x*(2*Wide(v[6])+3*x*v[7]));
    Wide r2=98304*(v[6]+3*x*v[7]), r3=25165824*Wide(v[7]);
    return {m*k,r,k+m*k1,k1+m*k2,k2+m*k3,k3,r1,r2,r3,std::min(x,1-x)/256};
}

struct Center {
    double a,d0,d1,d2,d3,r1,r2,r3;
};
struct Receiver {
    double tangent, own, other_minus_own, gap, x, y, u, v;
};
struct Path {
    Center c[ticks];
    Receiver head;
    Wide output;
};
static Path paths[2];

// Independent ordinary high-precision evaluation of the original rational decoder.
std::pair<Wide,Wide> direct_head(Wide x) {
    Wide y=x-anchor,u=fourth(x),v=fourth(y),sum=u+v;
    Wide low=slope[0]*x, high=-Wide(1)/2+slope[1]*y;
    Wide dw=4*x*x*x*y*y*y*(y-x)/square(sum);
    return {(v*low+u*high)/sum,(v*slope[0]+u*slope[1])/sum+(high-low)*dw};
}

std::pair<Wide,Wide> direct(int k,Wide delta,bool prepare=false) {
    Wide s=0,h=evaluate(0).r,p=0,q=0;
    for(int i=0;i<ticks;i++) {
        Wide m=s,u=i==0?base[k]+delta:0;
        for(int j=0;;j++) {
            if(j==24) throw std::runtime_error("reference root");
            auto f=evaluate(m);
            Wide d=1+A*f.c1+MU*f.r1;
            Wide gap=m-s+A*(f.c-u)+MU*(f.r-h);
            if(mag(gap)>Wide(1e-32)){m-=gap/d;continue;}
            Wide a=(p+MU*q+(i==0?A:0))/d;
            if(prepare) {
                if(!(f.edge>Wide(1e-5))) throw std::runtime_error("baseline near knot");
                paths[k].c[i]={double(a),double(d),double(A*f.c2+MU*f.r2),
                    double(A*f.c3+MU*f.r3),double(A*f.c4),
                    double(f.r1),double(f.r2),double(f.r3)};
            }
            p=2*a-p;
            q=(1-NU)*q+NU*f.r1*a;
            s=2*m-s;
            h=(1-NU)*h+NU*f.r;
            break;
        }
    }
    // log1p(expm1(s)) is exactly s in real arithmetic.
    auto result=direct_head(s);
    if(prepare) {
        Wide x=s-(k?anchor:0),y=s-(k?0:anchor);
        Wide gap=base[1-k]+slope[1-k]*y-(base[k]+slope[k]*x);
        paths[k].head={double(p),double(slope[k]),double(slope[1-k]-slope[k]),
                       double(gap),double(x),double(y),double(fourth(x)),double(fourth(y))};
        paths[k].output=result.first;
    }
    return {result.first,result.second*p};
}

inline double div4(double x,double d){return (2*x+d)*(x*x+square(x+d));}

// Let U=x^4, V=y^4 and w=U/(U+V), with x measured from the local anchor.
// Subtract w using its fourth-power divided differences, not two rounded weights.
inline std::pair<double,double> decode(const Receiver& h,double d,double jac) {
    double x=h.x+d,y=h.y+d,u=fourth(x),v=fourth(y),sum=u+v;
    double w=u/sum;
    double sec=(div4(h.x,d)*h.v-div4(h.y,d)*h.u)/((h.u+h.v)*sum);
    double dw=4*x*x*x*y*y*y*(y-x)/(sum*sum);
    double shared=h.own+h.other_minus_own*w;
    return {d*(shared+h.gap*sec),jac*(shared+(h.gap+h.other_minus_own*d)*dw)};
}

static thread_local unsigned fallback_count=0;
inline std::pair<double,double> fallback(int k,double delta) {
    ++fallback_count;
    auto q=direct(k,Wide(delta));
    return {double(q.first-paths[k].output),double(q.second)};
}

// Write the true state displacement as baseline_tangent*delta + (s,h).
// The tangent of the remainder is (p,q). Nothing is truncated: z is the
// entire midpoint displacement, and all quadratic through quartic terms remain.
inline std::pair<double,double> step(int k,double delta) {
    const Path& path=paths[k];
    double s=0,h=0,p=0,q=0;
    for(const Center& c:path.c) {
        // b = remainder in midpoint; z = a*delta+b
        // d0*b + z^2*(d1+z*(d2+z*d3)) = s+mu*h.
        double rhs=s+mu*h, lin=c.a*delta, b=rhs/c.d0;
        double z=lin+b;
        double corr=z*(2*c.d1+z*(3*c.d2+z*4*c.d3));
        b-=z*z*(c.d1+z*(c.d2+z*c.d3))/(c.d0+corr);
        z=lin+b;
        double nonlinear=z*z*(c.d1+z*(c.d2+z*c.d3));
        // A posteriori check on the small equation. If its cell or resolution
        // is in doubt, solve the unshifted full equation in wide arithmetic.
        double gap=c.d0*b+nonlinear-rhs;
        if(!(std::abs(z)<1.e-5 && std::abs(gap)<=
             1.e-13*(std::abs(b)+std::abs(nonlinear)+std::abs(rhs))))
            return fallback(k,delta);
        corr=z*(2*c.d1+z*(3*c.d2+z*4*c.d3));
        double db=(p+mu*q-c.a*corr)/(c.d0+corr);
        double dr=z*(2*c.r2+3*z*c.r3);
        p=2*db-p;
        q=(1-nu)*q+nu*(c.r1*db+dr*(c.a+db));
        s=2*b-s;
        h=(1-nu)*h+nu*(c.r1*b+z*z*(c.r2+z*c.r3));
    }
    return decode(path.head,path.head.tangent*delta+s,path.head.tangent+p);
}
} // namespace distributed_stable

inline void setup(){
    for(int k=0;k<2;k++) distributed_stable::direct(k,0,true);
}
inline std::pair<double,double> station(int parity,double delta){
    return distributed_stable::step(parity,delta);
}

#ifndef DIST_STABLE_LIBRARY
namespace distributed_stable {
using Row=std::array<double,count>;
using Record=std::array<double,4>;
Record stream(const Row& row,double scale) {
    double delta=0,peak=0,g=1,radius=0;
    for(int i=0;i<count;i++) {
        auto out=station(i&1,delta);
        peak=std::max(peak,std::abs(out.second-1));
        if(i) g*=out.second;
        delta=out.first+scale*row[i];
        radius=std::max(radius,std::abs(delta));
    }
    return {delta/scale,radius,g,peak};
}
int smoke();
}
int main(int argc,char** argv) {
    using namespace distributed_stable;
    if(fread(table,8,4096*8,stdin)!=4096*8)return 1;
    setup();
    if(argc==2 && !std::strcmp(argv[1],"--smoke"))return smoke();
    double scale;
    if(fread(&scale,8,1,stdin)!=1 || !(scale>0))return 2;
    Row row;
    std::vector<Row> rows;
    while(fread(row.data(),8,count,stdin)==count)rows.push_back(row);
    if(rows.empty() || rows.size()>4096)return 3;
    std::vector<Record> record(rows.size());
    #pragma omp parallel for schedule(dynamic,4)
    for(int n=0;n<int(rows.size());n++) record[n]=stream(rows[n],scale);
    if(fwrite(record.data(),sizeof(record[0]),record.size(),stdout)!=record.size())return 4;
    return 0;
}
namespace distributed_stable {
// The reference always solves the unshifted equations directly in binary128.
// Verify station values, the discrete tangent, direct finite differences and
// the four output columns for entire 1024-station rows. Only reads the table.
int smoke() {
    constexpr double scale=2.4e-10;
    const double points[]={0.,1.e-14,-1.e-14,1.e-12,-1.e-12,scale,-scale,
                          1.e-9,-1.e-9,1.e-8,-1.e-8,4.e-8,-4.e-8};
    double e_abs[2]={},e_rel[2]={},e_jac[2]={},e_fd[2]={},bend[2]={};
    bool ok=true;
    const Wide dh=Wide(1)/1000000000000LL;
    for(int k=0;k<2;k++){
        auto zero=station(k,0);
        ok=ok && zero.first==0 && std::abs(zero.second-1)<1.e-12;
        for(double delta:points) {
            Wide d=delta;
            auto ref=direct(k,d);
            auto got=station(k,delta);
            Wide answer=ref.first-paths[k].output;
            Wide fd=(direct(k,d+dh).first-direct(k,d-dh).first)/(2*dh);
            double err=double(mag(Wide(got.first)-answer));
            e_abs[k]=std::max(e_abs[k],err);
            if(delta!=0) e_rel[k]=std::max(e_rel[k],err/std::abs(delta));
            e_jac[k]=std::max(e_jac[k],double(mag(Wide(got.second)-ref.second)));
            e_fd[k]=std::max(e_fd[k],double(mag(Wide(got.second)-fd)));
            bend[k]=std::max(bend[k],std::abs(got.first-delta*zero.second));
            ok=ok && std::isfinite(got.first) && std::isfinite(got.second);
        }
        ok=ok && e_abs[k]<1.e-21 && e_rel[k]<2.e-12 && e_jac[k]<2.e-14 &&
           e_fd[k]<2.e-12 && bend[k]>1.e-15;
    }
    double worst[4]={};
    double zero=0,unit=0;
    for(int pattern=0;pattern<3;pattern++){
        Row row{};
        for(int j=0;j<count;j++) {
            if(pattern==1)row[j]=1./count;
            if(pattern==2)row[j]=((j*197+71)%1024-511.5)/65536.;
        }
        auto got=stream(row,scale);
        if(pattern==0){zero=got[0];ok=ok && zero==0 && got[1]==0;}
        if(pattern==1)unit=got[0];
        Wide d=0,r=0,g=1,p=0;
        for(int j=0;j<count;j++){
            int k=j&1;
            auto ref=direct(k,d);
            d=(ref.first-paths[k].output)+Wide(scale)*row[j];
            r=std::max(r,mag(d));
            if(j)g*=ref.second;
            p=std::max(p,mag(ref.second-1));
        }
        Wide correct[]={d/scale,r,g,p};
        for(int i=0;i<4;i++){
            ok=ok && std::isfinite(got[i]);
            worst[i]=std::max(worst[i],double(mag(Wide(got[i])-correct[i])));
        }
    }
    ok=ok && worst[0]<1.e-11 && worst[1]<1.e-21 && worst[2]<1.e-11 &&
       worst[3]<1.e-13 && fallback_count==0;
    std::printf("{\"stations_per_branch\":%zu,\"branches\":[",sizeof(points)/sizeof(points[0]));
    for(int k=0;k<2;k++)
        std::printf("%s{\"parity\":%d,\"max_value_error\":%.12g,\"max_error_per_abs_delta\":%.12g,"
                    "\"max_gradient_error\":%.12g,\"max_gradient_vs_fd\":%.12g,"
                    "\"max_nonlinear_correction\":%.12g}",k?",":"",k,e_abs[k],e_rel[k],e_jac[k],e_fd[k],bend[k]);
    std::printf("],\"zero_output\":%.12g,\"unit_output\":%.17g,\"chains\":3,"
                "\"max_chain_errors\":[%.12g,%.12g,%.12g,%.12g],\"fallback_count\":%u,\"ok\":%s}\n",
                zero,unit,worst[0],worst[1],worst[2],worst[3],fallback_count,ok?"true":"false");
    return ok?0:5;
}
}
#endif
