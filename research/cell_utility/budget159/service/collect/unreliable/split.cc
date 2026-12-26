// Conditional product overlap for two adjacent extreme ranks. No floating-point bound.
#include <algorithm>
#include <cassert>
#include <utility>
#include <cstdint>
#include <iostream>
#include <string>
#include <vector>
using V=std::uint64_t;
using W=__uint128_t;
using Row=std::vector<V>;
constexpr V U=V(1)<<58;
constexpr int N=78,K=16;
constexpr V lambda=31;

V unit(W x){
    assert(x<=U);
    return V(x);
}
V times(V a,V b){return unit(W(a)*b/U);}
V choose(int n,int r){
    V c=1;
    for(int j=1;j<=r;j++) c=c*(n+1-j)/j;
    return c;
}

struct Side {
    Row p;
    Row cdf;
    std::vector<std::vector<Row>> powers;
    Side():p(N),cdf(N+1),powers(N+1,std::vector<Row>(K+1)){
        std::cin>>cdf[0];
        assert(cdf[0]<=U);
        for(int i=0;i<N;i++){
            std::cin>>p[i];
            cdf[i+1]=unit(W(cdf[i])+p[i]);
        }
        assert(std::cin);
        for(int i=0;i<=N;i++){
            powers[i][0]={U};
            if(i==N) continue;
            for(int d=1;d<=K-2;d++){
                auto &prev=powers[i][d-1],&dest=powers[i][d];
                std::vector<W> sums(prev.size()+N-i-1);
                for(int j=i;j<N;j++)
                    for(size_t l=0;l<prev.size();l++) sums[l+j-i]+=W(p[j])*prev[l];
                for(W x:sums) dest.push_back(unit(x/U));
            }
        }
    }
    // Probability of r copies of a, t of b at specified positions.
    V mass(int a,int r,int b,int t) const {
        V m=U;
        for(int i=0;i<r;i++) m=times(m,p[a]);
        for(int j=0;j<t;j++) m=times(m,p[b]);
        return m;
    }
    // E[ X_(1) X_(2) ] given these discrete order statistics.
    V moment(int a,int r,int b,int t) const {
        if(r==1){
            assert(a<b && t>=1);
            return times(cdf[a]+p[a]/2,cdf[b]+p[b]/(t+1));
        }
        assert(a==b && r>=2 && !t);
        return unit(W(times(cdf[a],cdf[a]))+3*times(cdf[a],p[a])/(r+1)
                     +3*times(p[a],p[a])/((r+1)*(r+2)));
    }
};

struct Atom {
    V x=0,y=0,base=0;
    void insert(V a,V b){
        if(!a || !b) return;
        if(!y || W(a)*y<W(x)*b){ x=a; y=b; }
        base=unit(W(base)+b);
    }
    bool operator<(const Atom &v) const {return W(x)*v.y<W(v.x)*y;}
};

std::vector<Atom> group(const Side &q,const Side &p,int j,bool low){
    constexpr int step=256,offset=61*step;
    std::vector<Atom> bins(2*offset);
    const Side &tail=low?q:p;
    auto insert=[&](int a,int r,int b,int t){
        int d=j-r-t;
        if(d<0) return;
        V weight=choose(j,r)*choose(j-r,t);
        V u=unit(W(weight)*q.mass(a,r,b,t)),v=unit(W(weight)*p.mass(a,r,b,t));
        V g=tail.moment(a,r,b,t);
        if(low) u=times(u,g); else v=times(v,g);
        const auto &s=q.powers[b+1][d], &h=p.powers[b+1][d];
        assert(s.size()==h.size());
        for(size_t k=0;k<s.size();k++){
            V x=times(u,s[k]),y=times(v,h[k]);
            if(!x||!y) continue;
            // Label a partition by an integer exponent and the next 8 bits.
            int e=__builtin_clzll(y)-__builtin_clzll(x);
            W a=x,b=y;
            if(e<0) a<<=-e; else b<<=e;
            if(a<b){ a*=2; --e; }
            assert(a>=b && a<2*b);
            int pos=offset+step*e+int(step*(a-b)/b);
            bins.at(pos).insert(x,y);
        }
    };
    for(int a=0;a<N;a++){
        for(int r=2;r<=5;r++) insert(a,r,a,0);
        for(int b=a+1;b<N;b++)
            for(int t=1;t<=4;t++) insert(a,1,b,t);
    }
    std::vector<Atom> out;
    for(auto &z:bins) if(z.base){
        V x=unit(W(z.base)*z.x/z.y);
        if(x) out.push_back({x,z.base,0});
    }
    std::sort(out.begin(),out.end());
    return out;
}

W join(const std::vector<Atom> &a,const std::vector<Atom> &b){
    V prefix=0,rest=0;
    for(auto v:b) rest=unit(W(rest)+v.y);
    W value=0;
    size_t i=0;
    for(auto it=a.rbegin();it!=a.rend();++it){
        while(i<b.size() && W(lambda)*it->x*b[i].x<=W(it->y)*b[i].y){
            prefix=unit(W(prefix)+b[i].x);
            assert(rest>=b[i].y);
            rest-=b[i++].y;
        }
        value+=W(lambda)*it->x*prefix+W(it->y)*rest;
        assert(value<=W(U)*U);
    }
    return value;
}

std::string decimal(W v){
    std::string out;
    do {out+=char('0'+v%10);v/=10;} while(v);
    std::reverse(out.begin(),out.end());
    return out;
}

int main(){
    Side lq,lp,rq,rp;
    for(int j=2;j<=K-2;j++){
        auto a=group(lq,lp,j,true), b=group(rq,rp,K-j,false);
        std::cout<<j<<" "<<a.size()<<" "<<b.size()<<" "<<decimal(join(a,b))<<std::endl;
    }
}
