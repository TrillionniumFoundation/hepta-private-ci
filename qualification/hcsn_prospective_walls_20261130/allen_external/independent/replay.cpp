// Independent implementation of the released frozen two-layer/two-unit receiver.
#include <cmath>
#include <algorithm>
struct State {double m[4]{},w=0.,f=0.,e=0.,p=0.,a=0.;};
extern "C" void replay(int n,int arm,const double*x,const double*lower,const double*upper,
  const double*rec,const double*grid,const double*reset,const double*eq,const double*put,
  const double*tr,int nodes,double base,double gain,double*out){
  State s[4];
  for(auto &v:s)for(int k=0;k<4;k++){
    v.m[k]=reset[k];
    v.e+=reset[k]*.5*(eq[k]+eq[4+k]);
    v.p+=reset[k]*.5*(put[k]+put[4+k]);
  }
  const double soft=std::log1p(std::exp(-1.5));
  for(int t=0;t<n;t++){
    for(int l=0;l<2;l++){
      State a=s[2*l],b=s[2*l+1];
      for(int j=0;j!=2;j++){
        auto &now=s[2*l+j];auto &past=j?b:a;const bool toy=arm==2;
        double d=0;
        if(l==0)for(int k=0;k<12;k++)d+=lower[12*j+k]*x[12*t+k];
        else for(int k=0;k<2;k++)d+=upper[2*j+k]*(toy?s[k].a*gain:s[k].w);
        d+=rec[2*j]*(toy?a.a:a.w)+rec[2*j+1]*(toy?b.a:b.w);
        if(toy){now.a=std::tanh(d);continue;}
        double drive=std::tanh(d+.25*past.f),wall=std::log1p(gain*drive);
        double mass=0.,moment=0.;
        for(int k=0;k<4;k++){mass+=past.m[k];moment+=past.m[k]*grid[k];}
        double mu=base-.7*drive+soft*std::tanh(std::max(0.,past.e)/20.)*(.30-(mass>0?moment/mass:.30))
                  +(past.w-wall)*4.;
        if(arm==0)mu-=soft*std::tanh(std::max(0.,past.p)/20.);
        const double idx=(mu+8.)*(nodes-1)/16.;
        const int ix=std::min(nodes-2,int(idx));const double w=idx-ix;
        double dst[5]{};
        for(int k=0;k<4;k++)for(int h=0;h<5;h++)
          dst[h]+=past.m[k]*((1-w)*tr[25*ix+5*(1+k)+h]+w*tr[25*(ix+1)+5*(1+k)+h]);
        now.f=dst[0];now.w=wall;now.e=0.;now.p=0.;
        const double flag=(1+drive)/2.;
        for(int k=0;k<4;k++){
          now.m[k]=dst[k+1]+past.f*reset[k];
          now.e+=now.m[k]*((1-flag)*eq[k]+flag*eq[k+4]);
          now.p+=now.m[k]*((1-flag)*put[k]+flag*put[k+4]);
        }
      }
    }
    for(int j=0;j<2;j++){
      const State &z=s[2+j];double v=z.a;
      double vals[4];
      if(arm==2){vals[0]=v;vals[1]=2*v*v-1;vals[2]=4*v*v*v-3*v;vals[3]=8*v*v*v*v-8*v*v+1;}
      else{vals[0]=z.w;vals[1]=z.f;vals[2]=z.e/20;vals[3]=z.p/20;}
      for(int k=0;k<4;k++)out[8*t+2*k+j]=vals[k];
    }
  }
}
