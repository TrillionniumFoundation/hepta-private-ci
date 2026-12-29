// Separate scalar CPU check. No framework, BLAS or neural library.
// Derived from learn_ett_20261229/independent.cpp for 10-minute energy data.
#include <algorithm>
#include <array>
#include <cmath>
#include <iostream>
#include <stdexcept>
template<class T,size_t N> using A=std::array<T,N>;
using V=A<double,7>;
using Window=A<V,4032>;
using Vector=A<double,12>;
using Candidates=A<V,10>;
using Totals=A<Vector,7>;
constexpr A<int,8> lags{0,1,2,3,143,144,1007,1008};
constexpr A<int,3> leads{1,6,24};

void demand(bool ok) {
    if(!ok) throw std::runtime_error("energy domain");
}
template<class T> T read_block() {
    T x{};
    std::cin.read(reinterpret_cast<char*>(&x),sizeof(x));
    demand(bool(std::cin));
    return x;
}
template<class T> void write_block(const T& x) {
    std::cout.write(reinterpret_cast<const char*>(&x),sizeof(x));
    demand(bool(std::cout));
}
double sq(double x) {return x*x;}

template<int n, int m> void system(const Window& z,int lead,int column,V& result) {
    A<A<double,n>,n> l{};
    A<A<double,m>,n> right{};
    for(int a=0;a<n;++a) l[a][a]=12;
    auto feature=[&](int t,int j){return z[t-lags[j/m]][column+j%m];};
    for(int t=1008;t+lead<4032;++t) {
        A<double,n> in{};
        for(int j=0;j<n;++j) in[j]=feature(t,j);
        for(int a=0;a<n;++a) {
            for(int b=0;b<=a;++b) l[a][b]+=in[a]*in[b];
            for(int j=0;j<m;++j) right[a][j]+=in[a]*z[t+lead][column+j];
        }
    }
    for(int a=0;a<n;++a) {
        for(int b=0;b<=a;++b) {
            for(int k=0;k<b;++k) l[a][b]-=l[a][k]*l[b][k];
            if(a==b) {
                demand(l[a][b]>0.);
                l[a][b]=std::sqrt(l[a][b]);
            } else l[a][b]/=l[b][b];
        }
    }
    for(int j=0;j<m;++j) {
        for(int a=0;a<n;++a) {
            for(int b=0;b<a;++b) right[a][j]-=l[a][b]*right[b][j];
            right[a][j]/=l[a][a];
        }
        for(int a=n-1;a>=0;--a) {
            for(int b=a+1;b<n;++b) right[a][j]-=l[b][a]*right[b][j];
            right[a][j]/=l[a][a];
            result[column+j]+=feature(4031,a)*right[a][j];
        }
    }
}

struct Expert {
    V mean{},scale{};
    Window z{};
    explicit Expert(const Window& x) {
        for(int k=0;k<7;++k) {
            for(const auto& row:x) mean[k]+=row[k];
            mean[k]/=4032.;
            for(const auto& row:x) scale[k]+=sq(row[k]-mean[k]);
            scale[k]=std::sqrt(scale[k]/4032.+1.e-8);
            for(int t=0;t<4032;++t) z[t][k]=(x[t][k]-mean[k])/scale[k];
        }
    }
    Candidates emit(const Window& x,int h) const {
        Candidates out{};
        for(int k=0;k<7;++k) {
            out[0][k]=x[4031][k];
            for(int i=3888;i<4032;++i) out[1][k]+=x[i][k];
            out[1][k]/=144.;
            out[2][k]=x[4031+h-144][k];
            out[3][k]=x[4031+h-1008][k];
            for(int week=1;week<=4;++week) out[4][k]+=x[4031+h-week*1008][k]/4.;
            out[5][k]=out[4][k]+out[1][k]-mean[k];
        }
        double mass=0.;
        V denominator{};
        for(int lag=h;lag<=4020;++lag) {
            V error{},value{};
            double dist=0.;
            for(int k=0;k<7;++k) {
                for(int i=4020;i<=4031;++i) error[k]+=sq(z[i][k]-z[i-lag][k]);
                dist+=error[k];
                value[k]=x[4031-lag+h][k]+std::exp(-.25*h)*(x[4031][k]-x[4031-lag][k]);
            }
            double together=std::pow(dist/84+1./32.,-3.);
            mass+=together;
            for(int k=0;k<7;++k) {
                double self=std::pow(error[k]/12+1./32.,-3.);
                denominator[k]+=self;
                out[6][k]+=self*value[k];
                out[7][k]+=together*value[k];
            }
        }
        system<56,7>(z,h,0,out[9]);
        for(int k=0;k<7;++k) {
            out[6][k]/=denominator[k];
            out[7][k]/=mass;
            system<8,1>(z,h,k,out[8]);
            for(int j=8;j<10;++j) out[j][k]=mean[k]+scale[k]*out[j][k];
        }
        return out;
    }
};

int main() {
    static_assert(sizeof(Window)==4032*7*8);
    static_assert(sizeof(Candidates)==7*10*8);
    while(std::cin.peek()!=std::char_traits<char>::eof()) {
        Window w=read_block<Window>();
        Expert e(w);
        write_block(e.mean);
        write_block(e.scale);
        for(auto h:leads) write_block(e.emit(w,h));
    }
}
