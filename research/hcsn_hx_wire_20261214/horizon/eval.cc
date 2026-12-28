#include <cmath>
#include <algorithm>
extern "C" int calc(const double* grid,int nx,double rate,int n,int k,
                    const double* x,const long* i,const double* t,double* result){
  for(int z=0;z<n*k;z++){
    int col=z%k;
    if(!std::isfinite(x[z]) || x[z]*rate>=nx) return 1;
    int j=int(std::max(x[z],0.)*rate);
    double s=std::max(x[z],0.)-j/rate, r=t[col];
    auto a=grid+(i[col]*nx+j)*32;
    for(int c=0;c<2;c++){
      double y=0,dy=0,dx=0,mx=0;
      for(int l=0;l<4;l++){
        auto b=a+2*l+c;
        double u=((b[0]*r+b[8])*r+b[16])*r+b[24],v=(3*b[0]*r+2*b[8])*r+b[16];
        dx=dx*s+y; mx=mx*s+dy;
        y=y*s+u; dy=dy*s+v;
      }
      result[2*z+c]=y;
      result[2*(n*k+z)+c]=x[z]>0 ? dx:0.;
      result[2*(2*n*k+z)+c]=dy;
      result[2*(3*n*k+z)+c]=x[z]>0 ? mx:0.;
    }
  }
  return 0;
}
