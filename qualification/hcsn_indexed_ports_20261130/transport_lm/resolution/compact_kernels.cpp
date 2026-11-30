// Single-thread FP64 inference kernels. All arrays are contiguous and caller-owned.
#include <algorithm>
#include <array>
#include <cmath>
#include <vector>

namespace {
constexpr int cells=5;
constexpr int channel_count=16;
constexpr int control_count=65;
constexpr double edge[cells+1]={0.,.08,.185,.35,.625,INFINITY};

struct Interp {int i; double t;};
inline Interp bracket(double y,int n) {
    const int i=std::max(0,std::min(int(std::floor(y)),n-2));
    return {i,y-i};
}
struct Atom {double w,x;};
int atoms(const double* state,Atom* points) {
    int count=0;
    for (int j=0;j<cells;j++) {
        const double p=state[j];
        if (p<=1e-15) continue;
        const double lo=edge[j], hi=edge[j+1];
        const double m=std::clamp(state[cells+j]/p,lo,hi);
        const double v=std::max(0.,state[2*cells+j]/p-m*m);
        if (v<=1e-14 || m<=lo || m>=hi) {
            points[count++]={p,m};
        } else {
            const double a=std::min(m-lo,std::max(std::sqrt(v),v/(hi-m)));
            const double b=v/a;
            points[count++]={p*b/(a+b),m-a};
            points[count++]={p*a/(a+b),m+b};
        }
    }
    return count;
}
}

extern "C" int dense_price(int batches,int length,int n,int reset,const double* controls,
                           const double* table,const double* price,double* out) {
    std::vector<double> current(n),next(n);
    for (int b=0;b<batches;b++) {
        std::fill(current.begin(),current.end(),0.);
        current[reset]=1.;
        for (int t=0;t<length;t++) {
            const int pos=b*length+t;
            const double z=controls[pos];
            if (!(z>=-2. && z<=2.)) return 1;
            const auto [k,w]=bracket((z+2.)*16.,control_count);
            const double* base=table+k*n*n;
            std::fill(next.begin(),next.end(),0.);
            for (int i=0;i<n;i++) {
                const double prob=current[i];
                if (prob==0.) continue;
                const double* left=base+i*n;
                const double* right=left+n*n;
                for (int j=0;j<n;j++) next[j]+=prob*(left[j]+w*(right[j]-left[j]));
            }
            current.swap(next);
            std::fill_n(out+3*pos,3,0.);
            for (int i=0;i<n;i++)
                for (int j=0;j<3;j++) out[3*pos+j]+=current[i]*price[3*i+j];
        }
    }
    return 0;
}

extern "C" int compact_price(int batches,int length,int margin_count,double dx,const double* controls,
                             const double* table,int price_count,double pgap,const double* price,
                             double gamma,double* out) {
    double state[channel_count],next[channel_count];
    Atom current[2*cells],future[2*cells];
    for (int b=0;b<batches;b++) {
        std::fill_n(state,channel_count,0.);
        state[2]=1.; state[cells+2]=.25; state[2*cells+2]=.0625;
        int count=atoms(state,current);
        for (int t=0;t<length;t++) {
            const int pos=b*length+t;
            const double z=controls[pos];
            if (!(z>=-2. && z<=2.)) return 1;
            const auto [iz,tz]=bracket((z+2.)*16.,control_count);
            std::fill_n(next,channel_count,0.);
            for (int a=0;a<count;a++) {
                const double x=current[a].x, prob=current[a].w;
                if (!(x>=-1e-12 && x<=(margin_count-1)*dx+1e-12)) return 2;
                const auto [ix,tx]=bracket(std::clamp(x/dx,0.,double(margin_count-1)),margin_count);
                const double* s00=table+(iz*margin_count+ix)*channel_count;
                const double* s01=s00+channel_count;
                const double* s10=s00+margin_count*channel_count;
                const double* s11=s10+channel_count;
                for (int j=0;j<channel_count;j++) {
                    const double l=s00[j]+tx*(s01[j]-s00[j]);
                    const double r=s10[j]+tx*(s11[j]-s10[j]);
                    next[j]+=prob*(l+tz*(r-l));
                }
            }
            next[2]+=state[15]; next[cells+2]+=.25*state[15]; next[2*cells+2]+=.0625*state[15];
            const int next_count=atoms(next,future);
            double eq=0.,pt=0.;
            for (int a=0;a<next_count;a++) {
                const auto [w,x]=future[a];
                if (!(x>=-1e-12 && x<=(price_count-1)*pgap+1e-12)) return 3;
                const auto [ix,frac]=bracket(std::clamp(x/pgap,0.,double(price_count-1)),price_count);
                eq+=w*(price[ix]+frac*(price[ix+1]-price[ix]));
                pt+=w*std::exp(-gamma*(x-.04));
            }
            out[3*pos]=eq; out[3*pos+1]=pt; out[3*pos+2]=next[15];
            std::copy_n(next,channel_count,state);
            std::copy_n(future,next_count,current);
            count=next_count;
        }
    }
    return 0;
}
