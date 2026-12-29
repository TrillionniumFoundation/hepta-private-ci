// Scalar verification using only the prefix of a single sample.
// The regression uses independent Cholesky solves instead of BLAS matmul + solve.
#include <algorithm>
#include <array>
#include <cmath>
#include <iostream>
#include <stdexcept>
#include <vector>

template<class T,std::size_t N> using A=std::array<T,N>;
using V=A<double,3>;
using X=A<A<V,2>,96>;
using W=A<double,5>;
using E=A<V,5>;
using Output=A<V,13>;

void check(bool ok) {if(!ok) throw std::runtime_error("sensor verification");}
double square(double x) {return x*x;}
struct Stats {
    V mean{};
    double var=0.;
    Stats(const X& x,int t,int k) {
        for(int j=0;j<t;++j)
            for(int c=0;c<3;++c) mean[c]+=x[j][k][c];
        for(double& u:mean) u/=t;
        for(int j=0;j<t;++j)
            for(int c=0;c<3;++c) var+=square(x[j][k][c]-mean[c]);
        var=var/(3*t)+1e-8;
    }
};

V autoregressive(const X& x,int t,int k,int h,const Stats& s) {
    // Center in input units. Multiplying the standardized normal equations
    // by the common variance changes the diagonal regularizer to s.var.
    A<A<double,12>,12> l{};
    A<V,12> y{};
    for(int i=0;i<12;++i) l[i][i]=s.var;
    auto feature=[&](int j,int i){return x[j-4+i/3][k][i%3]-s.mean[i%3];};
    for(int j=4;j<=t-h;++j) {
        for(int a=0;a<12;++a) {
            auto z=feature(j,a);
            for(int b=0;b<=a;++b) l[a][b]+=z*feature(j,b);
            for(int c=0;c<3;++c) y[a][c]+=z*(x[j+h-1][k][c]-s.mean[c]);
        }
    }
    for(int i=0;i<12;++i) {
        for(int j=0;j<=i;++j) {
            for(int a=0;a<j;++a) l[i][j]-=l[i][a]*l[j][a];
            if(i==j) {check(l[i][j]>0);l[i][j]=std::sqrt(l[i][j]);}
            else l[i][j]/=l[j][j];
        }
    }
    V answer=s.mean;
    for(int c=0;c<3;++c) {
        for(int i=0;i<12;++i) {
            for(int j=0;j<i;++j) y[i][c]-=l[i][j]*y[j][c];
            y[i][c]/=l[i][i];
        }
        for(int i=11;i>=0;--i) {
            for(int j=i+1;j<12;++j) y[i][c]-=l[j][i]*y[j][c];
            y[i][c]/=l[i][i];
            answer[c]+=feature(t,i)*y[i][c];
        }
    }
    return answer;
}

double distance(const X& x,int t,int k,int lag,bool reverse,double var) {
    double err=0.;
    for(int i=0;i<12;++i) {
        int j=reverse?i:t-1-i;
        int s=reverse?j+lag:j-lag;
        check(j>=0 && j<t && s>=0 && s<t);
        for(int c=0;c<3;++c) err+=square(x[j][k][c]-x[s][k][c]);
    }
    return err/(36*var);
}

struct Options {
    A<E,3> methods{};
    V nearest{};
    double variance;
    Options(const X& x,int t,int k,int h) {
        check(48<=t && t<=96 && t-h>=12);
        Stats s(x,t,k),a(x,t,1-k);
        variance=s.var;
        V motion=x[t-1][k];
        for(int c=0;c<3;++c) motion[c]+=std::exp(-h*.5)*(motion[c]-x[t-2][k][c]);
        V ar=autoregressive(x,t,k,h,s);
        for(auto& method:methods) {
            method[0]=x[t-1][k];
            method[1]=motion;
            method[2]=s.mean;
            method[3]=ar;
        }
        A<double,3> mass{};
        double least=1e100;
        for(int lag=h;lag<=t-12;++lag) {
            double own=distance(x,t,k,lag,false,s.var);
            double aux=distance(x,t,1-k,lag,false,a.var);
            double rev=distance(x,t,1-k,lag,true,a.var);
            A<double,3> dist{(own+aux)*.5,own,(own+rev)*.5};
            int j=t-lag-1;
            if(dist[0]<least) {least=dist[0];nearest=x[j+h][k];}
            for(int v=0;v<3;++v) {
                double w=std::pow(dist[v]+1./32.,-3.);
                mass[v]+=w;
                for(int c=0;c<3;++c) {
                    methods[v][4][c]+=w*(x[j+h][k][c]+std::exp(-h*.25)*(x[t-1][k][c]-x[j][k][c]));
                }
            }
        }
        for(int v=0;v<3;++v)
            for(double& z:methods[v][4]) z/=mass[v];
    }
};

V combine(const E& f,const W& w) {
    double denom=0.;
    V result{};
    for(int j=0;j<5;++j) {
        denom+=w[j];
        for(int c=0;c<3;++c) result[c]+=f[j][c]*w[j];
    }
    for(auto& v:result) v/=denom;
    return result;
}

Output predict(const X& x,int k,int h) {
    A<W,4> loss{};
    int n=1+(96-h-48)/4;
    for(int step=0;step<n;++step) {
        int t=48+4*step;
        Options prev(x,t,k,h);
        for(int v=0;v<4;++v) {
            int target=48+4*(v==3?n-1-step:step)+h-1;
            check(target<96);
            for(int j=0;j<5;++j) {
                double err=0.;
                for(int c=0;c<3;++c)
                    err+=square(prev.methods[v%3][j][c]-x[target][k][c]);
                loss[v][j]+=std::min(4.,err/(3*prev.variance));
            }
        }
    }
    Options now(x,96,k,h);
    Output out{};
    for(int j=0;j<5;++j) out[1+j]=now.methods[0][j];
    out[6]=now.nearest;
    out[7]=now.methods[1][4];
    out[8]=combine(now.methods[0],W{1,1,1,1,1});
    for(int v=0;v<4;++v) {
        W w{};
        for(int j=0;j<5;++j) w[j]=1./square(loss[v][j]/n+1./64);
        out[v==0?12:8+v]=combine(now.methods[v%3],w);
    }
    return out;
}

int main() {
    X x{};
    static_assert(sizeof(X)==96*6*8 && sizeof(Output)==13*3*8);
    while (std::cin.peek()!=std::char_traits<char>::eof()) {
        std::cin.read(reinterpret_cast<char*>(&x),sizeof(X));
        check(bool(std::cin));
        for (int h:{1,8,32}) {
            for(int k=0;k<2;++k) {
                Output y=predict(x,k,h);
                std::cout.write(reinterpret_cast<char*>(y.data()),sizeof(Output));
                check(bool(std::cout));
            }
        }
    }
}
