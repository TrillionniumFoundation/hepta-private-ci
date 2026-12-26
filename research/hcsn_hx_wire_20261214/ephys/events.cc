#include <cmath>
#include <algorithm>
#include <cstdint>
// Row layout: time step in intrinsic units, drive scale, drive offset,
// risk gain, restoring gain, refractory samples. Current is in nA.
extern "C" int batch(const double* table, double c0, double p0, const double* current,
                     int n,const double* configs,int m,int kind, std::uint8_t* events){
    for(int i=0;i<m;++i){
        const double *p=configs+6*i;
        auto* out=events+n*i;
        int ref=0;
        double x=.32,a=0.,V=0.,h=0.;
        for(int j=0;j<n;++j){
            out[j]=0;
            if(kind==0){
                if(ref>0){--ref;continue;}
                V+=p[0]*(p[1]*current[j]+p[2]-V);
                if(V>=1.){out[j]=1;V=0.;ref=int(p[5]);}
            }else{
                double z=std::max(x,0.);
                if(!(z<5.)) return -1;
                int k=int(z*1024.);
                double t=z-k/1024.;
                const double *u=table+8*k;
                double c=((u[0]*t+u[2])*t+u[4])*t+u[6];
                double b=((u[1]*t+u[3])*t+u[5])*t+u[7];
                double force=p[3]*(b-p0);
                double v=kind==1 ? .45*std::tanh(p[1]*current[j]+p[2]) :
                         .32*p[1]*current[j]*(1-h);
                double y=x+p[0]*(.32-x-p[4]*(c-c0)-force+a-v);
                a+=p[0]*.4*(force-a);
                if(x>0 && y<=0)out[j]=1;
                if(kind==1)x=y;
                else{
                    double t=std::min(0.,y);
                    double g=t*t/(t*t+p[2]*p[2]);
                    if(kind==3){
                        double u=std::min(1.,-t/p[2]);
                        g=u*u*(3.-2.*u);
                    }
                    x=g==1. ? .32 : y+g*(.32-y);
                    a*=1.-g;
                    h=p[5]>0 ? (1-g)*h*std::exp(-1./p[5])+g : 0.;
                }
            }
        }
    }
    return 0;
}
