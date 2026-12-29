// Standalone, one-frame-at-a-time CPU checker supplied with F32 hidden vectors.
// The current frame can settle the preceding action but cannot label itself.
#include <array>
#include <algorithm>
#include <cmath>
#include <cfenv>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <vector>
using I=std::int64_t;
constexpr I Q=I(1)<<24;
constexpr double R=65./64.;
constexpr int W=1024;
template<typename T, std::size_t N> using A=std::array<T,N>;
using Row=A<float,W+1>;
using Vec=A<I,W>;
using QRow=A<I,W+1>;
using Pair=A<double,2>;
using Flags=A<I,2>;
using Output=A<I,28>;

void guard(bool ok) {if(!ok) throw std::runtime_error("unexpected delayed input");}
template<typename T> T get() {
    T value{};std::cin.read(reinterpret_cast<char*>(&value),sizeof(value));
    guard(bool(std::cin)); return value;
}
template<typename T> void put(const T& value) {
    std::cout.write(reinterpret_cast<const char*>(&value),sizeof(value)); guard(bool(std::cout));
}
template<std::size_t N> A<I,N> q24(const A<float,N>& input) {
    A<I,N> out{};
    for(std::size_t k=0;k<N;k++) {
        guard(std::isfinite(input[k])&&std::abs(input[k])<=8.0f);
        out[k]=I(std::nearbyint(std::ldexp(double(input[k]),24)));
    }
    return out;
}
I readout(const Vec& h,const QRow& w) {
    __int128_t s=__int128_t(w[W])*Q;
    for(int k=0;k<W;k++) s+=__int128_t(w[k])*h[k];
    return I(s/Q);
}
struct Counts {
    Flags n{},good{};
    void record(int state,int label) {
        guard(state==0||state==1);
        n[state]++;good[state]+=label;
    }
    Pair posterior(int sign) const {
        I N=n[0]+n[1],m=good[0]+good[1];
        const double q=(m+0.5)/(N+1);
        Pair answer{q,q};
        for(int z=0;z<2;z++) {
            if(n[z]<2) continue;
            I d=N*good[z]-n[z]*m;
            answer[z]=std::clamp(q+double(sign*d)/((N+1)*(n[z]+2)),0.,1.);
        }
        return answer;
    }
};

struct Ledger {
    int last=-1,action=-1;
    Counts raw{},paired{},frozen{};
    std::vector<int> keys,labels;
    void observe(int y,I perc) {
        guard(y==0||y==1);
        if(last>=0) raw.record(last,y);
        if(action>=0) {
            paired.record(action,y);
            keys.push_back(action);
            labels.push_back(y);
        }
        last=y;
        action=(std::abs(perc)<=65*Q/64 && (y ? perc>0 : perc<0)) ? y : -1;
    }
    Pair conditional(int mode) const {
        if(mode==5) return frozen.posterior(1);
        if(mode==1) return paired.posterior(0);
        if(mode==0||mode==4) return paired.posterior(mode==0 ? 1 : -1);
        Counts permuted;
        for(std::size_t j=0;j<keys.size();j++) {
            std::size_t t=mode==2?keys.size()-1-j:(j+3)%keys.size();
            permuted.record(keys[j],labels[t]);
        }
        return permuted.posterior(1);
    }
};

int main() {
    guard(std::fesetround(FE_TONEAREST)==0);
    const auto heads=get<A<Row,28>>();
    A<QRow,28> q{};
    for(int k=0;k<28;k++) q[k]=q24(heads[k]);
    A<Ledger,92> memory{};
    for(int t=0;t<47;t++) {
        guard(get<I>()==t);
        const auto events=get<A<I,92>>();
        const auto hidden=get<A<A<float,W>,92>>();
        A<Output,92> original{};
        A<A<Row,6>,92> writes{};
        A<A<I,6>,92> scores{};
        A<A<double,3>,92> controls{};
        for(int i=0;i<92;i++) {
            const Vec h=q24(hidden[i]);
            for(int k=0;k<28;k++) original[i][k]=readout(h,q[k]);
            auto& ledger=memory[i];
            const I perc=original[i][0];
            ledger.observe(int(events[i]),perc);
            if(t<31) continue;
            if(t==31) ledger.frozen=ledger.paired;
            for(int a=0;a<6;a++) {
                const Pair values=ledger.conditional(a);
                const double b=(values[1]-values[0])/(2.*R);
                const double c=0.5*(values[1]+values[0]);
                Row& result=writes[i][a];
                for(int k=0;k<=W;k++) {
                    double v=b*double(heads[0][k]);
                    if(k==W) v+=c;
                    result[k]=ledger.action<0 ? heads[8][k] : float(v);
                }
                scores[i][a]=readout(h,q24(result));
                if(a==0) {
                    Pair cheap=ledger.raw.posterior(1);
                    controls[i][0]=cheap[ledger.last];
                    controls[i][1]=0.5*(cheap[0]+cheap[1])+(cheap[1]-cheap[0])*(2*ledger.last-1)/(2.*R);
                    controls[i][2]=ledger.action<0?double(original[i][8])/Q:c+b*(double(perc)/Q);
                }
            }
        }
        put(original);
        if(t>=31) {put(writes);put(scores);put(controls);}
        std::cout.flush();
    }
    guard(std::cin.peek()==EOF);
    return 0;
}
