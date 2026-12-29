// A separate long-double path for the masked PM credit, full ridge and scoring identities.
#include <algorithm>
#include <array>
#include <cmath>
#include <iostream>
#include <stdexcept>
using R=long double;
template<int n>using V=std::array<R,n>;
template<int n>using G=std::array<V<n>,n>;
using Payload=std::array<double,101>;
void check(bool b){if(!b)throw std::runtime_error("PM domain");}

template<int n>R dot(const V<n>& x,const V<n>& y){
    R value=0;
    for(int i=0;i<n;++i)value+=x[i]*y[i];
    return value;
}
template<int n>V<n> capped(V<n> v){
    R norm=0;
    for(auto x:v)norm+=std::abs(x);
    if(norm>.25L)for(auto& x:v)x/=(4*norm);
    return v;
}
R clip(R x){return std::clamp(x,1.L/16,15.L/16);}
void peak(R& hi,R a,R b=0){hi=std::max(hi,std::abs(a-b));}

template<int n>struct System{
    G<n> a{};
    V<n> v{};
    System(){for(int i=0;i<n;++i)a[i][i]=4;}
    V<n> solve(V<n> rhs)const{
        G<n> lower{};
        for(int i=0;i<n;++i){
            for(int j=0;j<=i;++j){
                R x=a[i][j];
                for(int k=0;k<j;++k)x-=lower[i][k]*lower[j][k];
                if(i==j){check(x>0);lower[i][i]=std::sqrt(x);}
                else lower[i][j]=x/lower[j][j];
            }
            for(int j=0;j<i;++j)rhs[i]-=lower[i][j]*rhs[j];
            rhs[i]/=lower[i][i];
        }
        for(int i=n-1;i>=0;--i){
            for(int j=i+1;j<n;++j)rhs[i]-=lower[j][i]*rhs[j];
            rhs[i]/=lower[i][i];
        }
        return rhs;
    }
    R forecast(const V<n>& x,R base)const{
        return base+dot<n>(capped<n>(solve(v)),x);
    }
    void add(const V<n>& x,R residual){
        for(int i=0;i<n;++i){
            v[i]+=x[i]*residual;
            for(int j=0;j<n;++j)a[i][j]+=x[i]*x[j];
        }
    }
};

struct Residual{
    System<24> combined;
    R top=1.L/256,bottom=1.L/128;
    V<2> step(const System<16>& cheap,const V<16>& m,const V<8>& f,
              R b,R M,R y,bool valid){
        V<24> x{};
        V<8> tail{};
        V<16> cross{};
        auto coefficient=combined.solve(combined.v);
        std::copy(m.begin(),m.end(),x.begin());
        for(int j=0;j<8;++j){tail[j]=coefficient[16+j];x[16+j]=f[j];}
        auto gamma=capped<8>(tail);
        for(int i=0;i<16;++i)for(int j=0;j<8;++j)
            cross[i]+=combined.a[i][16+j]*gamma[j];
        auto shift=cheap.solve(cross);
        R delta=dot<8>(gamma,f)-dot<16>(m,shift);
        R alpha=std::clamp(top/bottom,0.L,1.L);
        if(valid){
            top+=delta*(y-M);
            bottom+=delta*delta;
            combined.add(x,y-b);
        }
        return {alpha,delta};
    }
};

struct Lane{
    System<8> previous,hourly;
    System<16> cheap;
    std::array<Residual,3> residual{};
    G<12> k{};
    V<12> errors{};
    V<28> total{};
    int count=0;
    Lane(){for(int i=0;i<12;++i)k[i][i]=1;}
    void step(const Payload& a){
        for(auto v:a)check(std::isfinite(v));
        check((a[100]==0 || a[100]==1)&&a[1]>0);
        const bool valid=a[100]==1;
        const double* p=a.data()+71;
        const double* w=a.data()+12;
        R z=(R(a[99])-a[0])/a[1];
        R y=.5L+.5L*z/(1+std::abs(z));
        R mass=0,analytic=0,price=0;
        V<12> gradient{};
        for(int i=0;i<12;++i){
            check(w[i]>=0);
            mass+=w[i];
            analytic+=R(w[i])*p[i];
            for(int j=0;j<12;++j)gradient[i]+=k[i][j]*w[j];
            price+=gradient[i]*w[i];
        }
        peak(errors[0],mass,1);
        for(int i=0;i<12;++i)
            peak(errors[1],w[i]>0?gradient[i]-price:std::min<R>(0,gradient[i]-price));
        peak(errors[2],analytic,p[17]);
        peak(errors[3],analytic,p[18]);
        R b=p[18];
        V<8> o{},h{};
        V<16> m{};
        for(int i=0;i<8;++i){
            o[i]=m[i]=a[24+i];
            h[i]=m[8+i]=a[32+i];
        }
        R M=cheap.forecast(m,b);
        peak(errors[4],clip(previous.forecast(o,b)),p[19]);
        peak(errors[5],clip(hourly.forecast(h,b)),p[20]);
        peak(errors[6],M,a[70]);
        peak(errors[7],clip(M),p[21]);
        int feature[]{56,40,48};
        for(int j=0;j<3;++j){
            V<8> f{};
            std::copy_n(a.begin()+feature[j],8,f.begin());
            auto result=residual[j].step(cheap,m,f,b,M,y,valid);
            peak(errors[8],result[0],a[64+j]);
            peak(errors[9],result[1],a[67+j]);
            if(j!=1)peak(errors[10+j/2],clip(M+result[0]*result[1]),p[22+j/2]);
        }
        if(valid){
            previous.add(o,y-b);
            hourly.add(h,y-b);
            cheap.add(m,y-b);
            for(int i=0;i<12;++i)for(int j=0;j<12;++j)
                k[i][j]+=(p[i]-y)*(p[j]-y);
            for(int i=0;i<28;++i)total[i]+=(p[i]-y)*(p[i]-y);
            ++count;
        }
    }
};

int main(){
    std::array<Lane,3> lanes{};
    int frames=0;
    while(std::cin.peek()!=std::char_traits<char>::eof()){
        for(auto& s:lanes){
            Payload a{};
            std::cin.read(reinterpret_cast<char*>(a.data()),sizeof(a));
            check(bool(std::cin));
            s.step(a);
        }
        ++frames;
    }
    check(frames>0);
    auto emit=[](R x){
        double value=x;
        std::cout.write(reinterpret_cast<char*>(&value),sizeof(value));
    };
    emit(frames);
    for(auto& s:lanes){
        check(s.count>0);
        emit(s.count);
        for(auto x:s.errors)emit(x);
        for(auto x:s.total)emit(x/s.count);
    }
    return 0;
}
