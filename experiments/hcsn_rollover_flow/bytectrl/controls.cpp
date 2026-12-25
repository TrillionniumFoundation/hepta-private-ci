// Causal mechanism controls. Input columns match causal/counts.cpp.
#include <algorithm>
#include <cmath>

using namespace std;
constexpr int W=32;

extern "C" void controls(const double* row,int n,int mode,double a,double* out) {
    double spike=0.,trace=0.,voltage=0.;
    for(int i=0;i<n;++i) {
        const int off=int(row[10*i+1]);
        const double e=row[10*i+9];
        if(!off) {spike=trace=voltage=0.;}
        if(mode<2) {
            // Read state before incorporating e_i.
            out[2*i]=(mode==0)?spike:voltage;
            out[2*i+1]=trace;
            double v=.80*voltage+e;
            spike=(v>=a)?1.:0.;
            voltage=v-a*spike;
            trace=.946*trace+.054*spike;
        } else {
            const int start=i-off;
            auto error=[&](int j){return j<start?0.:row[10*j+9];};
            const double q=error(i-1),r=error(i-2);
            // Single-head causal attention with fixed query/key/value maps.
            // exp() arguments are bounded in magnitude by 32.
            double den=0.,val=0.,lag=0.;
            for(int j=max(start,i-W);j<i;++j) {
                const double k=error(j-1),l=error(j-2);
                const double w=exp(a*(q*k+r*l));
                den+=w; val+=w*error(j); lag+=w*k;
            }
            out[2*i]=den>0?val/den:0.;
            out[2*i+1]=den>0?lag/den:0.;
        }
    }
}
