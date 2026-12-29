// Independent CPU audit. Input holds only base F32 rows, first-eight labels,
// relative times and F32 hidden vectors. No Python forecast or update is read.
#include <algorithm>
#include <array>
#include <cfenv>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <stdexcept>
using i64=std::int64_t;
using wide=__int128_t;
template<typename T, std::size_t N> using A=std::array<T,N>;
using Hidden=A<i64,1024>;
using Row=A<float,1025>;
using QRow=A<i64,1025>;
using Score=A<i64,28>;
using State=A<wide,28>;
using Local=A<i64,33>;
using Actions=A<Local,7>;
using Table=A<Score,16>;
constexpr i64 Q=1LL<<24,F=1LL<<37,TAU=3600000000LL;

void check(bool ok) {if(!ok) throw std::runtime_error("audit invariant");}
template<typename T> T input() {
    T data{};
    std::cin.read(reinterpret_cast<char*>(&data),sizeof(data));
    check(bool(std::cin)); return data;
}
template<typename T> void output(const T& data) {
    std::cout.write(reinterpret_cast<const char*>(&data),sizeof(data)); check(bool(std::cout));
}
i64 clip(i64 x) {return std::clamp<i64>(x,0,Q);}
int position(int k) {return k==0 ? 1024 : 16+32*(k-1);}
i64 quant(float x) {
    check(std::isfinite(x)&&std::abs(x)<=8.f);
    return static_cast<i64>(std::nearbyint(std::ldexp(static_cast<double>(x),24)));
}
template<std::size_t N> A<i64,N> integers(const A<float,N>& raw) {
    A<i64,N> v{};
    std::transform(raw.begin(),raw.end(),v.begin(),quant);
    return v;
}
i64 score(const Hidden& h,const QRow& row) {
    wide z=wide(row[1024])*Q;
    for(int i=0;i<1024;i++) z+=wide(h[i])*row[i];
    check(std::abs(static_cast<i64>(z/Q))<=8*Q);
    return static_cast<i64>(z/Q);
}
i64 mul(i64 x,i64 y) {
    // Exact for the operands here. Q24 x Q24 takes at most 51 bits.
    check(std::abs(x)<=3*Q&&std::abs(y)<=Q);
    return static_cast<i64>(std::nearbyint(std::ldexp(double(x)*double(y),-24)));
}
i64 sum_abs(const Local& v) {i64 r=0; for(i64 z:v) r+=std::abs(z); return r;}
void limit(Local& v) {
    for(auto& x:v) x=std::clamp<i64>(x,-Q/4,Q/4);
    auto s=sum_abs(v);
    if(s>Q/2) for(auto& x:v) x=static_cast<i64>(wide(x)*(Q/2)/s);
    check(sum_abs(v)<=Q/2);
}
A<State,8> trace(const Table& s,const A<i64,16>& t,int start) {
    A<State,8> states{};
    for(int i=0;i<8;i++) for(int k=0;k<28;k++) {
        const wide z=wide(s[i+start][k])*F;
        if(i==0) states[i][k]=z;
        else {
            const i64 dt=t[start+i]-t[start+i-1];
            check(dt>0&&dt<(1LL<<56));
            states[i][k]=(states[i-1][k]*TAU+z*dt)/(TAU+dt);
        }
    }
    return states;
}
struct Fit {
    Local raw{};
    Actions eligibility{};
    Row row{};
    i64 exponent=-1;
    i64 bound=0;
};
i64 local(const Local& difference,const Hidden& h) {
    wide total=wide(std::abs(difference[0]))*Q;
    for(int l=1;l<33;l++) total+=wide(std::abs(difference[l]))*std::abs(h[position(l)]);
    return static_cast<i64>((total+Q-1)/Q);
}
Fit write(int mode,const Row& parent,const A<Hidden,16>& h,const Table& s,
          const A<State,8>& slow,const A<std::uint8_t,8>& y) {
    Fit result;
    result.row=parent;
    Local affine{};
    for(int j=0;j<7;j++) {
        int target=j;
        if(mode==2) target=6-j;
        if(mode==3) target=(j+3)%7;
        i64 signal=Q*y[target+1]-clip(s[target][8]);
        if(mode==1) signal=0;
        if(mode==4) signal=-signal;
        const i64 p=clip(s[j][8]);
        const i64 z=clip(static_cast<i64>(slow[j][8]/F));
        if(mode==7) {
            affine[0]+=mul(Q/8,signal);
            affine[1]+=mul(mul(Q/8,2*z-Q),signal);
            continue;
        }
        const i64 conf=mode==5 ? Q : Q-std::abs(p-z);
        Local v{};
        for(int k=0;k<33;k++) v[k]=k ? h[j][position(k)] : Q;
        wide squared=0;
        for(i64 a:v) squared+=wide(a)*a;
        wide d=std::max(squared,(wide(Q)*sum_abs(v)+2)/3);
        auto& elig=result.eligibility[j];
        for(int k=0;k<33;k++) {
            elig[k]=static_cast<i64>(wide(v[k])*Q*conf/d);
            result.raw[k]+=mul(mul(Q/8,elig[k]),signal);
        }
        check(sum_abs(elig)<=3*Q);
    }
    if(mode==7) {
        limit(affine);
        double a=double(affine[0])/Q,b=double(affine[1])/Q;
        for(int i=0;i<=1024;i++) {
            double tmp=double(parent[i])*(1.0+2.0*b);
            result.row[i]=static_cast<float>(i==1024 ? tmp+a-b : tmp);
        }
        return result;
    }
    limit(result.raw);
    const auto old=integers(parent);
    for(int e=0;e<=(mode==6 ? 0 : 24);e++) {
        Row trial=parent;
        Local diff{};
        for(int k=0;k<33;k++) {
            int i=position(k);
            trial[i]=static_cast<float>(double(parent[i])+std::ldexp(double(result.raw[k]),-24-e));
            diff[k]=quant(trial[i])-old[i];
        }
        const i64 bound=8*sum_abs(diff)-7*std::abs(diff[0]);
        bool ok=bound<=Q/8;
        for(int j=0;j<8;j++) {
            const i64 p=clip(s[j][8]);
            if(2*local(diff,h[j])>std::min(p,Q-p)) ok=false;
        }
        if(mode!=6&&!ok) continue;
        if(sum_abs(diff)==0) break;
        const auto updated=integers(trial);
        for(int j=0;j<16;j++) {
            const i64 shift=std::abs(score(h[j],updated)-s[j][8]);
            check(shift<=local(diff,h[j])&&local(diff,h[j])<=bound);
        }
        result.row=trial; result.exponent=e; result.bound=bound; break;
    }
    return result;
}
int main() {
    check(sizeof(float)==4&&sizeof(wide)==16&&std::fesetround(FE_TONEAREST)==0);
    const auto rows=input<A<Row,28>>();
    A<QRow,28> matrix{};
    for(int k=0;k<28;k++) matrix[k]=integers(rows[k]);
    for(int n=0;n<92;n++) {
        const auto y=input<A<std::uint8_t,8>>();
        const auto times=input<A<i64,16>>();
        A<Hidden,16> h{};
        Table s{};
        for(int j=0;j<16;j++) {
            h[j]=integers(input<A<float,1024>>());
            for(int k=0;k<28;k++) s[j][k]=score(h[j],matrix[k]);
        }
        output(s);
        const auto before=trace(s,times,0);
        output(before);
        A<A<i64,8>,8> posterior{};
        for(int i=0;i<8;i++) {
            const Fit r=write(i,rows[8],h,s,before,y);
            if(i<7) {output(r.eligibility);output(r.raw);output(r.exponent);output(r.bound);}
            output(r.row);
            const auto q=integers(r.row);
            for(int j=0;j<8;j++) posterior[j][i]=score(h[j+8],q);
        }
        output(posterior);
        for(int j=0;j<8;j++) s[j+8][8]=posterior[j][0];
        const auto after=trace(s,times,8);
        output(after);
    }
    check(std::cin.peek()==EOF);
    return 0;
}
