// Coupled additive Brownian increments on four endpoint grids. No claim
// that a discrete first crossing is a certified continuous-time crossing.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <iomanip>
#include <random>

constexpr double R=.014;
constexpr int D=9;
double f[D],k[D],a;
struct Value{double x,y;};
Value rhs(Value s,bool boost){
    const double x=std::clamp(s.x,-1.,1.);
    double y=f[D-1],z=k[D-1];
    for(int i=D-2;i>=0;i--){y=y*x+f[i];z=z*x+k[i];}
    if(boost)return {(y+z/a-1)*x,0.};
    return {y*x+a*s.y,z*x-.03*s.y};
}
Value next(Value s,bool boost,double dt,double kick){
    Value p=rhs(s,boost);
    Value q=rhs({s.x+dt*p.x+kick,s.y+dt*p.y},boost);
    return {s.x+.5*dt*(p.x+q.x)+kick,s.y+.5*dt*(p.y+q.y)};
}
int main(int argc,char**argv){
    if(argc!=2)return 1;
    const int paths=std::atoi(argv[1]);
    std::cin>>a;
    for(int n=0;n<D;n++)std::cin>>f[n]>>k[n];
    if(!std::cin)return 1;
    std::cout<<"cell,sigma,paths,step,endpoint_exits,bridge_estimate,coarse_only_vs_finest,fine_only_vs_finest\n";
    for(bool boost:{false,true}){
        for(double sigma:{.0003,.0004,.0008,.001,.0015,.002,.004,.0055,.006,.0065,.007,.008}){
            if((boost&&sigma<.004)||(!boost&&sigma>.004))continue;
            std::mt19937_64 random(92749);
            std::normal_distribution<double> normal;
            std::array<int,4> exits{},coarse{},fine{};
            std::array<double,4> bridge{};
            double scale=sigma/R;
            for(int p=0;p<paths;p++){
                Value z[4]{};
                bool escaped[4]{};
                double alive[]={1.,1.,1.,1.};
                // Always draw the complete path, even after escape, to allow
                // identical Brownian paths across levels and both cells.
                for(int t=0;t<3000;t++){
                    double inc[8];
                    for(double& v:inc)v=normal(random)*std::sqrt(.025)*scale;
                    if(escaped[0]&&escaped[1]&&escaped[2]&&escaped[3])continue;
                    for(int l=0;l<4;l++){
                        const int count=8>>l;
                        const double dt=.025*(1<<l);
                        if(l)for(int j=0;j<count;j++)inc[j]=inc[2*j]+inc[2*j+1];
                        for(int j=0;j<count&&!escaped[l];j++){
                            Value old=z[l],cur=next(old,boost,dt,inc[j]);
                            z[l]=cur;
                            if(cur.x*cur.x+cur.y*cur.y>=1){
                                escaped[l]=true;
                                alive[l]=0;
                            }else if(boost){
                                double d=scale*scale*dt;
                                double e1=2*(1-cur.x)*(1-old.x)/d;
                                double e2=2*(1+cur.x)*(1+old.x)/d;
                                if(std::min(e1,e2)<40.)
                                    alive[l]*=std::max(0.,1.-std::exp(-e1)-std::exp(-e2));
                            }
                        }
                    }
                }
                for(int l=0;l<4;l++){
                    exits[l]+=escaped[l];bridge[l]+=1.-alive[l];
                    coarse[l]+=escaped[l]&&!escaped[0];fine[l]+=!escaped[l]&&escaped[0];
                }
            }
            for(int l=0;l<4;l++){
                std::cout<<(boost?"reinforced":"original")<<","<<sigma<<","<<paths<<","
                         <<.025*(1<<l)<<","<<exits[l]<<",";
                if(boost)std::cout<<std::setprecision(14)<<bridge[l]/paths;
                std::cout<<","<<coarse[l]<<","<<fine[l]<<"\n";
            }
            std::cout<<std::flush;
        }
    }
}
