// Aggregate byte counts, an exact causal suffix cache and delayed feedback.
// The caller holds all bytes in RAM. No file or model is written here.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <unordered_map>
#include <vector>

using namespace std;
using Map = unordered_map<uint64_t,int>;

namespace {
constexpr int orders[] = {1,2,4,6};
inline uint64_t mask(int n) {return (uint64_t(1)<<(8*n))-1;}
inline int get(const Map& m,uint64_t k) {
    auto it=m.find(k); return it==m.end()?0:it->second;
}
struct Counts {
    int base[256]{},n=0;
    array<Map,4> totals,next;
    void add(uint64_t ctx,int length,int c) {
        ++n; ++base[c];
        for(int j=0;j<4 && orders[j]<=length;++j) {
            uint64_t key=ctx&mask(orders[j]);
            ++totals[j][key]; ++next[j][(key<<8)|c];
        }
    }
    double prob(uint64_t ctx,int length,int c,double& first,int& support) const {
        double p=(base[c]+.5)/(n+128.);
        first=p; support=0;
        for(int j=0;j<4 && orders[j]<=length;++j) {
            uint64_t key=ctx&mask(orders[j]);
            int t=get(totals[j],key);
            p=(get(next[j],(key<<8)|c)+8.*p)/(t+8.);
            if(j==0) first=p;
            if(t) support=t;
        }
        return p;
    }
};
}

extern "C" void counts(const uint8_t* data,const int32_t* lengths,const int32_t* roles,
                       int files,int test_segment,double* outputs) {
    Counts table;
    Map prior;
    uint64_t remove=1;
    for(int i=0;i<64;++i) remove*=257;
    for(int file=0;file<files;++file) {
        int n=lengths[file],role=roles[file];
        int segment=role==0?32768:(role==3?test_segment:1024);
        uint64_t rolling=0,ctx=0;
        Map last;
        vector<int> next(n,-1);
        for(int i=0;i<n;++i) {
            rolling=rolling*257+(data[i]+1);
            if(i>=64) rolling-=remove*(data[i-64]+1);
            bool fresh=false;
            if(i>=63) {
                auto [it,added]=prior.emplace(rolling,role);
                fresh=added || it->second==role;
            }
            int offset=i%segment;
            if(!offset){last.clear();ctx=0;}
            double *o=outputs+10*i;
            int actual=data[i];
            if(role==0) {
                table.add(ctx,offset,actual);
            } else {
                o[0]=fresh && offset>=63;
                o[1]=offset;
                int support;
                o[3]=table.prob(ctx,offset,actual,o[2],support);
                o[4]=support;
                if(offset>=3) {
                    uint64_t key=ctx&mask(3);
                    int head=get(last,key)-1, best=0,index=-1;
                    // Prefixes end before their associated byte. The current byte
                    // is never examined in a match or its tie-breaking rule.
                    int walked=0;
                    for(int j=head;j>=0 && walked<8;j=next[j],++walked) {
                        int k=3;
                        while(k<32 && k<offset && j-k>i-offset && data[i-1-k]==data[j-1-k])++k;
                        if(k>best){best=k;index=j;}
                    }
                    if(index>=0) {
                        double dummy; int d;
                        int copy=data[index];
                        o[5]=best; o[6]=i-index;
                        o[7]=table.prob(ctx,offset,copy,dummy,d);
                        o[8]=(copy==actual);
                        o[9]=o[8]-o[7];
                    }
                    next[i]=head;
                    last[key]=i+1;
                }
            }
            ctx=(ctx<<8)|actual;
        }
        data+=n; outputs+=n*10;
    }
}

// Same update and interpolation coefficients as flow.kernel, gain 1.5.
// State sent to the gate *before* receiving the current match residual.
extern "C" int states(const double* rows,int n,const double* table,int mode,
                      double param,double rmid,double drmid,double* out) {
    constexpr double dt=.45,eps=.12;
    double s=0,h=0;
    for(int i=0;i<n;++i) {
        const double* x=rows+i*10;
        if(x[1]==0) s=h=0;
        out[i*2]=s;out[i*2+1]=h;
        if(mode==0) {
            h+=(dt*eps)*(s-h);
            s=param*s+(1-param)*x[9];
        } else {
            double q=.1+s,k,r,initial;
            if(mode==1) {
                if(abs(q)>=8) return 1;
                double z=(q+8)*256;
                int j=int(floor(z));double t=z-j;
                auto eval=[&](int i,double f) {
                    const double* a=table+i;
                    return a[0]+f*(a[1]+f*(a[2]+f*a[3]));
                };
                k=eval(8*j,t);
                r=1.5*eval(8*j+4,t);
                double a=8.1*256;
                initial=1.5*eval(8*int(a)+4,a-int(a));
            } else {
                double t=clamp(.5+s*(-drmid/(3*rmid)),0.,1.);
                k=1+.7*(q>0)*q*q/(.4+q*q);
                r=3*rmid*(1-3*t*t+2*t*t*t);
                initial=1.5*rmid;
            }
            if(x[1]==0) {h=initial;out[i*2+1]=h;}
            s+=dt*(-k*s-r+h+param*x[9]);
            h+=dt*eps*(r-h);
        }
    }
    return 0;
}
