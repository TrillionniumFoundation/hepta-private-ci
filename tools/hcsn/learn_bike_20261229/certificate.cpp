// Prefix-optimality and residual calibration certificates from independent long-double arithmetic.
#include <algorithm>
#include <array>
#include <cmath>
#include <iostream>
#include <stdexcept>
using F=long double;
template<int n>using Vec=std::array<F,n>;
template<int n>using Mat=std::array<Vec<n>,n>;
using Frame=std::array<double,67>;
void require(bool x){if(!x)throw std::runtime_error("invalid certificate");}
template<int n>Vec<n> solve(const Mat<n>& a,const Vec<n>& b){
    Vec<n> v{};
    Mat<n> l{};
    for(int i=0;i<n;++i){
        for(int j=0;j<=i;++j){
            F z=a[i][j];
            for(int k=0;k<j;++k)z-=l[i][k]*l[j][k];
            if(i==j){require(z>0);l[i][i]=std::sqrt(z);}
            else l[i][j]=z/l[j][j];
        }
        v[i]=b[i];
        for(int j=0;j<i;++j)v[i]-=l[i][j]*v[j];
        v[i]/=l[i][i];
    }
    for(int i=n-1;i>=0;--i){
        for(int j=i+1;j<n;++j)v[i]-=l[j][i]*v[j];
        v[i]/=l[i][i];
    }
    return v;
}
template<int n>struct Regression{
    Vec<n> v{};
    Mat<n> g{};
    Regression(){for(int j=0;j<n;++j)g[j][j]=4;}
    F step(const Vec<n>& x,F base,F y){
        auto beta=solve<n>(g,v);
        F l1=0,inc=0;
        for(int j=0;j<n;++j){
            l1+=std::abs(beta[j]);inc+=beta[j]*x[j];
            v[j]+=(y-base)*x[j];
            for(int k=0;k<n;++k)g[j][k]+=x[j]*x[k];
        }
        return std::clamp(base+inc/std::max<F>(1,4*l1),1.L/16,15.L/16);
    }
};
struct Lane{
    F previous=0;
    Mat<12> k{};
    Vec<8> ema{};
    Regression<4> direct;
    Regression<8> smooth,hidden;
    Vec<26> loss{};
    Lane(){for(int i=0;i<12;++i)k[i][i]=1;}
    Vec<7> step(const Frame& a){
        auto x=&a[40],w=&a[12];
        F z=(F(a[66])-a[0])/a[1],y=.5L+.5L*z/(1+std::abs(z));
        F price=0,mass=0,pred=0;
        Vec<12> grad{};
        for(int j=0;j<12;++j){
            require(w[j]>=0);
            mass+=w[j];pred+=F(w[j])*x[j];
            for(int h=0;h<12;++h)grad[j]+=k[j][h]*w[h];
            price+=w[j]*grad[j];
        }
        F violation=0;
        for(int j=0;j<12;++j){
            F e=grad[j]-price;
            violation=std::max(violation,w[j]>0?std::abs(e):-e);
            for(int h=0;h<12;++h)k[j][h]+=(x[j]-y)*(x[h]-y);
        }
        F b=x[18];
        Vec<4> r{x[0]-.5L,x[3]-b,x[7]-b,previous};
        Vec<8> f{};
        for(int j=0;j<4;++j){
            r[j]=std::clamp(2*r[j],-1.L,1.L);
            ema[j]=(ema[j]+r[j])/2;
            ema[j+4]=(7*ema[j+4]+r[j])/8;
        }
        for(int j=0;j<8;++j)f[j]=a[32+j];
        previous=y-b;
        for(int j=0;j<26;++j)loss[j]+=(x[j]-y)*(x[j]-y);
        return {std::abs(mass-1),violation,std::abs(pred-x[17]),std::abs(pred-b),
                std::abs(direct.step(r,b,y)-x[19]),std::abs(smooth.step(ema,b,y)-x[20]),
                std::abs(hidden.step(f,b,y)-x[21])};
    }
};
int main(){
    std::array<Lane,21> states{};
    Vec<7> maxerr{};
    for(int t=0;t<668;++t)for(auto& stream:states){
        Frame a{};
        std::cin.read(reinterpret_cast<char*>(a.data()),sizeof(a));
        require(bool(std::cin));
        for(auto v:a)require(std::isfinite(v));
        auto e=stream.step(a);
        for(int i=0;i<7;++i)maxerr[i]=std::max(maxerr[i],e[i]);
    }
    require(std::cin.peek()==std::char_traits<char>::eof());
    auto emit=[](F x){double value=x;std::cout.write(reinterpret_cast<char*>(&value),sizeof(value));};
    for(auto x:maxerr)emit(x);
    for(auto& state:states)for(auto x:state.loss)emit(x/668);
    return 0;
}
