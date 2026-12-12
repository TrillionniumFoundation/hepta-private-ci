// The backward recursion uses an arbitrary scale and normalizes each edge posterior
// locally. Its normalization is independent of the predictive probabilities.
#include <algorithm>
#include <cmath>
#include <cstdint>
using namespace std;
constexpr int N=5,L=64;
using row = double[N];
extern "C" int replay(int n,int wait,const row *E,const uint8_t *bin,
                      const double *pi,const double *f,double *out,double *counts,
                      double *probes,double *diagnostics) {
  long double aggregate[19]={};
  for (int b=0;b<n;++b) {
    row ready[L],blocked[L];
    double loss=0;
    for (int t=0;t<L;++t) {
      int j=b*L+t;
      double ready_mass=0,z=0,norm=0;
      if(t) for(int i=0;i<N;++i) ready_mass+=ready[t-1][i];
      const double p=t?f[bin[j]]:0;
      for(int i=0;i<N;++i) {
        double keep=t?blocked[t-1][i]+(1-p)*ready[t-1][i]:pi[i];
        double draw=p*pi[i]*ready_mass;
        norm+=keep+draw;
        z+=(keep+draw)*E[j][i];
        ready[t][i]=(wait?keep:keep+draw)*E[j][i];
        blocked[t][i]=wait?draw*E[j][i]:0;
      }
      if (!(z>0&&z<=1+1e-13)) return 1;
      diagnostics[0]=max(diagnostics[0],abs(norm-1));
      diagnostics[1]=max({diagnostics[1],z-*max_element(E[j],E[j]+N),*min_element(E[j],E[j]+N)-z});
      for(int i=0;i<N;++i) {ready[t][i]/=z; blocked[t][i]/=z;}
      loss-=log(z);
      if(probes) probes[j]=z;
    }
    out[b]=loss;
    double s[19]={};
    row r,d;
    fill(r,r+N,1.);fill(d,d+N,1.);
    for(int t=L-1;t>=1;--t) {
      int j=b*L+t,g=bin[j];
      const double p=f[g];
      row stay,draw;
      double a=0,u=0,v=0,m=0,same=0;
      for(int i=0;i<N;++i) {
        stay[i]=E[j][i]*r[i];
        draw[i]=pi[i]*E[j][i]*(wait?d[i]:r[i]);
        a+=ready[t-1][i];
        u+=ready[t-1][i]*stay[i]*(1-p);
        v+=blocked[t-1][i]*stay[i];
        m+=draw[i];
        same+=ready[t-1][i]*draw[i]*p;
      }
      const double reset=p*a*m;
      const double den=u+v+reset;
      if (!(den>0)) return 2;
      s[5+g]+=reset/den;
      s[11+g]+=u/den;
      s[17]+=v/den;
      s[18]+=(reset-same)/den;
      double scale=0.;
      for(int i=0;i<N;++i) {
        s[i]+=p*a*draw[i]/den;
        r[i]=(1-p)*stay[i]+p*m;
        d[i]=stay[i];
        scale=max({scale,d[i],r[i]});
      }
      for(int i=0;i<N;++i) {r[i]/=scale;d[i]/=scale;}
    }
    double z=0;
    for(int i=0;i<N;++i) z+=ready[0][i]*r[i];
    if (!(z>0)) return 3;
    for(int i=0;i<N;++i) s[i]+=ready[0][i]*r[i]/z;
    for(int i=0;i<19;++i) aggregate[i]+=s[i];
  }
  for(int i=0;i<19;++i) counts[i]=double(aggregate[i]);
  return 0;
}

