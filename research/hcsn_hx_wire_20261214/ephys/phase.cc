#include <algorithm>
#include <cmath>
#include <cstdint>
// Euler integration on the lift of a circle. No state reset at the event.
extern "C" int phase(const double* table,double c0,double p0,const double* current,
                    int n,const double* params,int m,double scale,
                    std::uint8_t* ev,double* stats){
    constexpr double pi=3.14159265358979323846;
    for (int row=0;row<m;row++){
        auto q=params+5*row;
        auto e=ev+n*row;
        const double dt=q[0],r=q[1],k=q[2],g=q[3],rho=q[4];
        double theta=-pi/2,a=0.,da=0.,tangent=0.,filt=0.,peak=0.;
        double next=pi,signal=0.,vjp=0.,step=0.;
        for(int i=0;i<n;i++){
            filt+=rho*(current[i]-filt);
            const double u=std::cos(theta),v=std::sin(theta);
            const double x=.32*(1+u)+.16*v*(1+v);
            const double dx=-.32*v+.16*u*(1+2*v);
            const double d2=-.32*u+.16*(-v-2*v*v+2*u*u);
            const double z=std::max(0.,x);
            if(!(z<5.)) return 1;
            const int idx=int(1024*z);
            const double t=z-idx/1024.;
            auto b=table+8*idx;
            const double C=((b[0]*t+b[2])*t+b[4])*t+b[6];
            const double D=((b[1]*t+b[3])*t+b[5])*t+b[7];
            const double Cx=x>0 ? (3*b[0]*t+2*b[2])*t+b[4]:0.;
            const double Dx=x>0 ? (3*b[1]*t+2*b[3])*t+b[5]:0.;
            const double R=g*(D-p0),F=k*(C-c0)+R-a;
            const double phi=r*filt*scale-1.-dx/.32*F;
            const double dF=(k*Cx+g*Dx)*dx*tangent-da;
            const double dphi=r*filt-(d2*tangent*F+dx*dF)/.32;
            const double change=dt*(1-u+(1+u)*phi);
            step=std::max(step,std::abs(change));
            da+=.4*dt*(g*Dx*dx*tangent-da);
            a+=.4*dt*(R-a);
            tangent+=dt*(v*(1.-phi)*tangent+(1+u)*dphi);
            theta+=change;
            e[i]=theta>=next;
            if(e[i]){
                const double sn=std::sin(theta);
                const double xp=.32*(1+std::cos(theta))+.16*sn*(1+sn);
                if(!(x>0.&&xp<=0.)) return 2;
                next+=2*pi;
            }
            peak=std::max(peak,std::abs(tangent));
            signal+=std::cos(theta)/n;
            vjp-=std::sin(theta)*tangent/n;
        }
        stats[4*row]=peak;
        stats[4*row+1]=signal;
        stats[4*row+2]=vjp;
        stats[4*row+3]=step;
    }
    return 0;
}
