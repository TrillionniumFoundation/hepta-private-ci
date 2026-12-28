// Causal diffusive chain in local retarded times. All values are doubles.
#include <cmath>
#include <algorithm>
#include <cstdio>
#include <stdexcept>
#include <vector>
using std::vector;
constexpr int bins=32768;
double coeff[bins][8];
struct Y{
    double x,h;
    Y operator+(Y z) const{return {x+z.x,h+z.h};}
    Y operator*(double a) const{return {x*a,h*a};}
};
double cubic(const double* a,double x){return ((a[0]*x+a[1])*x+a[2])*x+a[3];}
double limit(double q){
    // C1 quadratic shoulders in normalized quote units.
    const double l=std::expm1(-.23),u=std::expm1(.17);
    const double w=l-std::expm1(-.25),v=std::expm1(.19)-u;
    if(q<l){double a=std::min(2*w,l-q);return l-a+a*a/(4*w);}
    if(q>u){double a=std::min(2*v,q-u);return u+a-a*a/(4*v);}
    return q;
}
Y rhs(Y z,double u){
    double p=(z.x+.5)*bins;
    if(!(p>=0&&p<bins))throw std::domain_error("out of interpolant");
    int j=int(p);p-=j;
    auto c=coeff[j];
    double loss=cubic(c+4,p)-z.h;
    return {u-cubic(c,p)-loss,.03*loss};
}
void simulate(int n,double dt,double coupling,int mode,double noise,double rest,int seconds,int anchor){
    vector<Y> z(n+1),a(n+1),b(n+1),c(n+1),d(n+1);
    z[0]={.105,rest};
    for(int i=1;i<=n;i++)z[i]=mode==0?Y{.05,rest}:
                      i%2==0?Y{-.325,.59}:Y{.325,.01};
    int count=0;
    vector<int> spikes(n+1,0);
    vector<double> last(n+1,-1),late(n+1,0),far(n+1,0),dev(n+1,0);
    auto stage=[&](vector<Y>& out,const vector<Y>& prev,double scale,double t){
        double src=0,root=0;
        for(int j=0;j<=n;j++){
            Y r=z[j]+prev[j]*scale;
            double q=std::expm1(r.x-.05);
            double lead=anchor&&j%4==1?.1*src+.9*root:src;
            double u=j?coupling*(lead-q):0;
            out[j]=rhs(r,u);
            double perturb=noise==0?0:noise>0?(j==0?noise*std::sin(.23*t):0):
                           -noise*std::sin(.23*t+.71*j);
            src=limit(q+perturb);
            if(!j)root=src;
        }
    };
    int steps=std::lround(seconds/dt);
    for(int i=0;i<steps;i++){
        double t=dt*i;
        stage(a,d,0,t);stage(b,a,.5*dt,t+.5*dt);
        stage(c,b,.5*dt,t+.5*dt);stage(d,c,dt,t+dt);
        for(int j=0;j<=n;j++){
            double old=z[j].x;
            z[j]=z[j]+(a[j]+b[j]*2+c[j]*2+d[j])*(dt/6);
            if(old>0&&z[j].x<=0){
                double when=t+dt*old/(old-z[j].x);
                last[j]=when;
                if(when>=seconds-400)spikes[j]++;
            }
            if(t>=seconds-400){
                double e=std::max(std::abs(z[j].x-z[0].x),std::abs(z[j].h-z[0].h)/2.4);
                late[j]=std::max(late[j],e);
            }
            double v=std::abs(z[j].x-z[0].x);
            if(v>2.e-4)far[j]=t+dt;
            dev[j]=std::max(dev[j],v);
        }
        if(t>=seconds-400)count++;
    }
    double global=0,gap=0;
    for(int j=1;j<=n;j++){
        global=std::max(global,late[j]);
        gap=std::max(gap,std::abs(last[j]-last[0]));
    }
    for(int j=0;j<=n;j+=(j?j:1)){
        if(!std::isfinite(late[j])||count==0)throw std::domain_error("numerics");
        std::printf("%d %.14g %.14g %.14g %d %.14g %.14g %.14g %.14g\n",j,far[j],late[j],last[j],spikes[j],dev[j],z[j].x,global,gap);
    }
}
int main(){
    if(std::fread(coeff,sizeof(coeff),1,stdin)!=1)return 1;
    int n,mode,seconds,anchor;
    double dt,k,noise,rest;
    while(std::scanf("%d%lf%lf%d%lf%lf%d%d",&n,&dt,&k,&mode,&noise,&rest,&seconds,&anchor)==8)
        simulate(n,dt,k,mode,noise,rest,seconds,anchor);
}
