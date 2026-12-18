#include "envelope.hpp"
#include <string>
// All divisions of nonnegative integers. Probability masses have 63 fractional
// bits. The grid ratio is (M+1)/M, with 16 bits in the rounding probability.
constexpr int M=1024, BITS=16;
constexpr uint64_t UNIT=uint64_t(1)<<63, R=1<<BITS;
constexpr int AXIS=16*M;
struct Shift{ int jump; uint64_t up; };
struct Bucket {
    int left=0, right=0;
    std::vector<uint64_t> mass;
    uint64_t get(int j) const { return mass[j-left]; }
};
struct Geometry {
    std::array<U,2*AXIS+1> low,high;
    std::array<Shift,8193> plus,minus;
    Geometry(bool relaxed) {
        low[AXIS]=high[AXIS]=ONE;
        for(int t=1;t<=AXIS;++t){
            low[AXIS+t]=low[AXIS+t-1]*(M+1)/M;
            high[AXIS+t]=(high[AXIS+t-1]*(M+1)+M-1)/M;
            low[AXIS-t]=low[AXIS-t+1]*M/(M+1);
            high[AXIS-t]=(high[AXIS-t+1]*M+M)/(M+1);
        }
        for(int sign:{-1,1}){
            mpq_class g(M+1,M), value(1);
            int j=0;
            for(int i=0;i<=4096;++i) {
                mpq_class ratio(8192+sign*i,8192);
                ratio.canonicalize();
                while(value>ratio){value/=g;--j;}
                while(value*g<=ratio){value*=g;++j;}
                mpq_class a=(ratio/value-1)*M*R;
                mpz_class r=a.get_num()/a.get_den();
                if(relaxed && r*a.get_den()<a.get_num()) ++r;
                assert(0<=r && r<=R);
                (sign>0?plus:minus)[i]={j,r.get_ui()};
            }
        }
    }
    // Minimum integer index j satisfying the relaxed or strict crossing test.
    int boundary(U f,bool relaxed)const {
        if(f>=TARGET)return -AXIS;
        const auto& arr=relaxed?high:low;
        return std::lower_bound(arr.begin(),arr.end(),TARGET-f)-arr.begin()-AXIS;
    }
};

static int margin(int n,bool relaxed) {
    // relaxed >= 1.6 sqrt(n) + n/(8M), strict >= 3 sqrt(n)
    int x=0;
    if(relaxed) {
        while(25*x*x<64*n)++x;
        return x+(n+8*M-1)/(8*M);
    }
    while(x*x<9*n)++x;
    return x;
}

static int bet(int t,int k) {
    int d=1<<(32-__builtin_clz(t+1));
    return 2*k>t ? ((2*k-t)*d/(2*t))*(8192/d):0;
}

static void scatter(Bucket& dst,const Bucket& src,Shift move,int cut) {
    int start=src.left+move.jump;
    int end=std::min(cut,src.right+move.jump);
    if(end<=start)return;
    uint64_t* to=dst.mass.data()+(start-dst.left);
    const auto* from=src.mass.data();
    if(move.up==0) {
        for(int i=0;i<end-start;++i)to[i]+=from[i]>>1;
    } else {
        for(int i=0;i<end-start;++i) {
            uint64_t z=from[i];
            to[i]+=U(z)*(R-move.up)>>(BITS+1);
            if(i+start+1<cut)to[i+1]+=U(z)*move.up>>(BITS+1);
        }
    }
}
static bool checkpoint(int n){return n==20||n==24||n==40||n==256||n==1024||n==4096;}

static int run(bool relaxed) {
    Geometry g(relaxed);
    std::vector<Bucket> prev(LAST+1),next(LAST+1);
    prev[0]={0,1,{UNIT}};
    int top=0,base=0;
    for(int n=1;n<=LAST;++n) {
        auto f=high_point(n,top+1);
        uint64_t errors=0;
        int newtop=-1, newbase=LAST+1;
        int delta=margin(n,relaxed);
        for(int k=top+1;k>=base;--k) {
            U F=0;
            for(int j=1;j<=7;++j) {
                int d=1<<j;
                F+=f[j-1];
                f[j-1]=f[j-1]*(d-1)/(d+1);
            }
            int cut=AXIS;
            if(n>=FIRST) {
                U bound=F+(relaxed?256:0);
                cut=bound>=TARGET ? -AXIS : g.boundary(bound,relaxed)+(relaxed?-delta:delta);
            }
            int lo=AXIS,hi=-AXIS;
            Shift moves[2];
            for(int plus=0;plus<2;++plus){
                int i=k-plus;
                if(i<base||i>top||prev[i].left==prev[i].right)continue;
                auto pick=(plus?g.plus:g.minus)[bet(n-1,i)];
                moves[plus]=pick;
                int l=prev[i].left+pick.jump;
                int r=prev[i].right+pick.jump+(pick.up!=0);
                assert(l>=-AXIS&&r<=AXIS);
                lo=std::min(lo,l);
                hi=std::max(hi,r);
                errors+=2*(prev[i].right-prev[i].left);
            }
            auto& dst=next[k];
            dst.left=dst.right=0;
            hi=std::min(hi,cut);
            if(lo>=hi)continue;
            dst.left=lo; dst.right=hi;
            dst.mass.assign(hi-lo,0);
            for(int plus=0;plus<2;++plus){
                int i=k-plus;
                if(i>=base&&i<=top&&prev[i].left!=prev[i].right)
                    scatter(dst,prev[i],moves[plus],cut);
            }
            while(dst.right>lo && dst.get(dst.right-1)==0)--dst.right;
            if(dst.right==lo)continue;
            int a=lo;
            while(dst.get(a)==0)++a;
            if(a>lo){
                std::move(dst.mass.begin()+(a-lo),dst.mass.begin()+(dst.right-lo),dst.mass.begin());
                dst.left=a;
            }
            newtop=std::max(newtop,k);
            newbase=std::min(newbase,k);
        }
        if(!relaxed)std::cout<<"E "<<n<<" "<<top+1<<" "<<errors<<"\n";
        assert(newtop>=newbase && newtop<=n);
        for(int k=base;k<newbase;++k){prev[k]=Bucket{};next[k]=Bucket{};}
        top=newtop; base=newbase;
        prev.swap(next);
        if(checkpoint(n)) {
            std::cout<<n<<" "<<(relaxed?3:4);
            U row=0;
            for(int k=0;k<=top;++k) {
                U sum=0;
                if(k>=base)for(int j=prev[k].left;j<prev[k].right;++j)sum+=prev[k].get(j);
                row+=sum;
                std::cout<<" "<<std::hex<<uint64_t(sum)<<std::dec;
            }
            assert(row<=UNIT);
            std::cout<<"\n";
        }
    }
    return 0;
}
int main(int argc,char** argv) {
    assert(argc==2);
    std::string mode=argv[1];
    if(mode=="envelope")return envelope();
    if(mode=="relaxed")return run(true);
    if(mode=="strict")return run(false);
    return 1;
}
