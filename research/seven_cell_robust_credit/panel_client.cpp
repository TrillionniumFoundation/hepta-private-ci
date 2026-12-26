// Read only the currently revealed stage, emit each proposal before the next reveal.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>

using S = std::int64_t;
using U = std::uint64_t;
using W = std::int16_t;
using Byte = std::uint8_t;
extern "C" U tandem_margin(U,U,U,U);
extern "C" U removal_first(U,U,U,U);
extern "C" U removal_next(U,U,U,U,U,U);

constexpr S base = S{1} << 46;
constexpr int empty = -100000000;
enum { BOTH, RESERVE, CURRENT, LATER, SIGN, SKIP, COUNT };
using Votes = std::array<Byte,COUNT>;

static void require(bool condition) {
    if (!condition) std::exit(2);
}

struct Tree {
    std::array<int,2050> bin;
    Tree() { bin.fill(empty); }
    void put(int i,int x) {
        require(1<=i && i<=2049);
        for (; i<=2049; i+=i&-i) {
            if (bin[i]>=x) break;
            bin[i] = x;
        }
    }
    S get(int i) const {
        int value = empty;
        for (i=std::min(i,2049); i>0; i-=i&-i) value=std::max(value,bin[i]);
        return value;
    }
};

struct Cell {
    int m=0,n=0,z=0,p=0,top=empty,pair=empty,tied=0,down=0,up=0;
    Tree before,after;

    S sensitivity() const {
        S rise = std::min(0,p)+std::max(top,pair-p);
        S fall = std::max(0,n)+std::max(before.get(n+1088)-n,after.get(961-n));
        return std::max<S>({tied,rise,fall});
    }

    U margin() const {
        U value=tandem_margin(base+m,base+n,base+z,base+p);
        require(value<=8*base);
        return value;
    }

    void update(int c,int d,int e) {
        m+=c;
        if (d>0) {
            p+=e;
            top=std::max(top,c);
            pair=std::max(pair,c+e);
            up=std::max(up,e);
        } else if (d<0) {
            n+=e;
            down=std::max(down,-e);
            before.put(e+1089,c+e);
            after.put(961-e,c);
        } else {
            z+=e;
            tied=std::max(tied,c+e);
        }
    }
};

struct Series {
    Cell table[2][2][2];
    int cash[COUNT];
    int a=0,b=0,c=0;
    Votes initial{},u{},q{};
    Series() { for (int &v : cash) v=4096; }

    Votes first(int signal) {
        require(signal==0 || signal==1);
        a=signal;
        auto &lo=table[a][1][0];
        auto &hi=table[a][1][1];
        U x=lo.margin(),y=hi.margin();
        S bound=std::max(lo.sensitivity(),hi.sensitivity());
        for (int k=0;k<COUNT;k++) {
            U vote=0;
            if (k==BOTH || k==RESERVE) {
                vote=removal_first(x,y,k==BOTH?bound:0,cash[k]);
            } else if (cash[k]>=2176) {
                if (k==CURRENT) vote=lo.m+hi.m>0;
                if (k==SIGN) vote=a;
            }
            require(vote<=1);
            initial[k]=vote;
        }
        return initial;
    }

    Votes second(int valid,int value) {
        require((valid==0 || valid==1) && -1088<=value && value<=960);
        b=valid;
        c=value;
        auto &v=table[a][b][c>0];
        for (int k=0;k<COUNT;k++) {
            u[k]=initial[k]*b;
            cash[k]+=u[k]*c;
            require(cash[k]>=1088*u[k]);
            U vote=0;
            if (k<=LATER) {
                vote=removal_next(u[k],base+v.n,base+v.p,k==BOTH?v.down:0,k==BOTH?v.up:0,cash[k]);
            } else if (k==SIGN && cash[k]>=1088) {
                vote=c>0;
            }
            require(vote<=1);
            q[k]=vote;
        }
        return q;
    }

    void settle(int d,int e) {
        require(-1<=d && d<=1 && -1088<=e && e<=960);
        for (int k=0;k<COUNT;k++) {
            int v=((q[k]-u[k])*d>0)?q[k]:u[k];
            cash[k]+=v*e;
            require(cash[k]>=0);
        }
        table[a][b][c>0].update(c,d,e);
    }
};

int main() {
    std::uint32_t shape[2];
    require(std::fread(shape,sizeof(shape),1,stdin)==1);
    unsigned count=shape[0],steps=shape[1];
    require(count>=1 && count<=1024 && steps>=1 && steps<=32768);
    std::vector<Series> series(count);
    std::vector<W> input(2*count);
    std::vector<Votes> output(count);
    static_assert(sizeof(Votes)==COUNT);
    auto read=[&](unsigned size) {
        require(std::fread(input.data(),sizeof(W),size,stdin)==size);
    };
    auto emit=[&]() {
        require(std::fwrite(output.data(),sizeof(Votes),count,stdout)==count);
        require(std::fflush(stdout)==0);
    };
    for (unsigned t=0;t<steps;t++) {
        read(count);
        for (unsigned j=0;j<count;j++) output[j]=series[j].first(input[j]);
        emit();
        read(2*count);
        for (unsigned j=0;j<count;j++) output[j]=series[j].second(input[2*j],input[2*j+1]);
        emit();
        read(2*count);
        for (unsigned j=0;j<count;j++) series[j].settle(input[2*j],input[2*j+1]);
    }
    require(std::fgetc(stdin)==EOF && std::feof(stdin));
    for (auto &s:series) require(std::fwrite(s.cash,sizeof(int),COUNT,stdout)==COUNT);
    return 0;
}
