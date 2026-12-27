// Four trainable attention coefficients or four input-filter taps.
// The loss partials at the gate are supplied by Python.
#include <algorithm>
#include <cmath>
#include <vector>
using namespace std;

extern "C" int grad(const double* e,const int* off,int n,int mode,const double* p,
                    const double* table,double* out,const double* delta,double* gp) {
    vector<double> a(n), b(n);
    bool train=delta!=nullptr;
    double s=0.,h=0.,sp=0.;
    for(int i=0;i<n;++i) {
        int t=off[i],start=i-t;
        if(!t) s=h=sp=0.;
        auto err=[&](int j){return j<start?0.:e[j];};
        if(mode==3) {
            double x=err(i-1),y=err(i-2);
            double q=x*p[0]+y*p[2],r=x*p[1]+y*p[3],den=0.,v=0.,u=0.;
            double m=0.,l=0.,vc=0.,vd=0.,uc=0.,ud=0.;
            for(int j=max(start,i-32);j<i;++j) {
                double c=err(j-1),d=err(j-2),w=exp(q*c+r*d);
                den+=w; v+=w*e[j];u+=w*c;
                if(train) {
                    m+=w*c; l+=w*d;
                    vc+=w*e[j]*c;vd+=w*e[j]*d;
                    uc+=w*c*c;ud+=w*c*d;
                }
            }
            if(!t) {out[2*i]=out[2*i+1]=0.;continue;}
            out[i*2]=v/=den; out[2*i+1]=u/=den;
            if(train) {
                double dq=(delta[2*i]*(vc-m*v)+delta[2*i+1]*(uc-m*u))/den;
                double dr=(delta[2*i]*(vd-l*v)+delta[2*i+1]*(ud-l*u))/den;
                gp[0]+=x*dq;gp[1]+=x*dr;gp[2]+=y*dq;gp[3]+=y*dr;
            }
            continue;
        }
        double drive=0.;
        for(int j=0;j<4;++j) drive+=p[j]*err(i-j);
        out[2*i]=mode==2?sp:s;
        out[2*i+1]=h;
        if(mode==1) {
            if(abs(.1+s)>=8.) return 1;
            double z=(8.1+s)*256;
            int j=int(z);
            double d=z-j;
            auto val=[&](int i){auto c=table+i;return c[0]+d*(c[1]+d*(c[2]+d*c[3]));};
            auto der=[&](int i){auto c=table+i;return 256*(c[1]+d*(2*c[2]+d*3*c[3]));};
            double k=val(8*j),r=1.5*val(8*j+4),rx=1.5*der(8*j+4);
            if(!t) out[2*i+1]=h=r;
            a[i]=1-.45*(k+s*der(8*j)+rx);
            b[i]=.054*rx;
            s+=.45*(-k*s-r+h+drive);
            h+=.054*(r-h);
        } else if(mode==0) {
            h+=.054*(s-h);
            s=.55*s+.45*drive;
            a[i]=.55;b[i]=.054;
        } else {
            double v=.8*s+drive;
            sp=v>=1.;
            a[i]=1./pow(1.+abs(v-1.),2);
            s=v-sp;
            h+=.054*(sp-h);
        }
    }
    if(train && mode!=3) {
        double ds=0.,dh=0.,dz=0.;
        for(int i=n-1;i>=0;--i) {
            double du;
            if(mode==2) {
                du=ds+a[i]*(dz+.054*dh-ds);
                ds=.8*du;dh=.946*dh+delta[2*i+1];dz=delta[2*i];
            } else {
                du=.45*ds;
                double prev=ds;
                ds=ds*a[i]+dh*b[i]+delta[2*i];
                dh=.946*dh+(mode==1?.45:0.)*prev+delta[2*i+1];
            }
            for(int j=0;j<=min(3,off[i]);++j) gp[j]+=du*e[i-j];
            if(!off[i]) ds=dh=dz=0.;
        }
    }
    return 0;
}
