// Fresh-process reader for 16 independent windows. Logs only scalar numerical checks.
#include <algorithm>
#include <array>
#include <cmath>
#include <dlfcn.h>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <stdexcept>
#include <unordered_map>
#include <vector>

using U=uint64_t;
using B=uint8_t;
constexpr U radix=U(1)<<27, total=U(1)<<52;
using Kernel=uint32_t (*)(const void*,U,const void*,U,void*,U,U);
static Kernel read_mass=nullptr;
static_assert(sizeof(double)==8);

void require(bool flag,const char* what) {
    if(!flag) throw std::runtime_error(what);
}

U divide(__uint128_t numerator,U denominator) {
    require(denominator>0,"empty denominator");
    return U((numerator+denominator/2)/denominator);
}

struct Answer { U mass,denominator; double wb,maturity,mean,pair; };
static_assert(sizeof(Answer)==48);
struct Counts {
    std::array<uint16_t,256> n{};
    U size=0,types=0,continuations=0;
    bool add(B v) {
        const bool seen=n[v]++!=0;
        ++size;
        types+=!seen;
        continuations+=v>=128 && v<192;
        return seen;
    }
};
using Matrix=std::array<std::array<U,8>,257>;
using Weight=std::array<U,8>;
using Dense=std::array<U,257>;
using Evidence=std::array<U,8>;
using Scalar=std::array<double,4>;

struct Cell {
    U t=0, fast=0, slow=0, all=0;
    U hist=0;
    double f=0,s=0;
    int tag=2,remaining=-1,tail=0;
    std::unordered_map<U,Counts> counts;
    std::array<Counts*,7> active{};
    std::array<Scalar,7> mix{};
    Dense out{};
    Scalar denom{};
    U key(U k) const {
        const U marker=U(1)<<(8*k);
        return marker | (hist&(marker-1));
    }
    void feed(B x) {
        U hit=0;
        for(U k=0;k<=std::min<U>(t,6);k++) {
            if(counts[key(k)].add(x) && k) ++hit;
        }
        hist=(hist<<8)|x;
        ++t;
        require(t<=384,"extent");
        all+=hit;
        const U amount=divide(radix*hit,6);
        fast=divide(fast+amount,2);
        slow=divide(31*slow+amount,32);
        const double signal=hit/6.;
        f=(f+signal)/2;
        s=(31*s+signal)/32;
        if(x>=128 && x<192) {
            if(++tail>=6) remaining=-1; else if(remaining>0) --remaining;
        } else {
            tail=0;
            remaining=int(x>=194 && x<=244)+int(x>=224 && x<=244)+int(x>=240 && x<=244);
        }
        tag=remaining<0 ? 2 : int(remaining>0);
    }
    void issue(const Weight& w,Evidence& ev) {
        require(t>=1,"empty history");
        ++ev[0];
        U square=t*radix*radix;
        U maturity=U(std::sqrt((long double)square/1536)+.5L);
        require((__uint128_t)(2*maturity-1)*(2*maturity-1)*1536<=4*(__uint128_t)square &&
          (__uint128_t)(2*maturity+1)*(2*maturity+1)*1536>4*(__uint128_t)square,"sqrt rounding");
        const U rate=divide(maturity*(4*radix+3*fast-3*slow),4*radix);
        const double u=std::sqrt(t/1536.);
        const double g=u*(1+.75*(f-all/(6.*t)));
        const double h=u*(1+.75*(f-s));
        denom.fill(.25);
        active.fill(nullptr);
        Weight lambdas{};
        U parent=0;
        for(U k=0;k<=std::min<U>(t,6);k++) {
            auto it=counts.find(key(k));
            if(it==counts.end())break;
            ++ev[1];
            const Counts& row=it->second;
            U n=row.size,d=row.types;
            require(n>0 && n<=384 && d>=1 && d<=256 && (!k || parent>=n),"row");
            active[k]=&it->second;
            U a=k ? divide(rate*(parent-n),parent) : 3*radix/4;
            lambdas[6-k]=divide((__uint128_t)n*a*radix,n*a+d*radix);
            const double atten=k ? (parent-n)/double(parent) : 0;
            Scalar gain{1.,k?u*atten:.75,k?g*atten:.75,k?h*atten:.75};
            for(size_t j=0;j<4;j++) {
                double r=n*gain[j]/(d+n*gain[j]);
                mix[k][j]=r;
                denom[j]=r*row.continuations/n+(1-r)*denom[j];
            }
            parent=n;
        }
        U remain=total;
        for(U i=0;i<7;i++) {
            require(w[i]==divide((__uint128_t)remain*lambdas[i],radix),"coefficient readback");
            remain-=w[i];
            ev[2]+=w[i]!=0;
        }
        require(w.back()==remain && remain>=451,"prior");
        ev[3]=std::min(ev[3],remain);
        ev[4]=std::max(ev[4],remain);
        Matrix table;
        table[0].fill(1);
        table[0][7]=256;
        for(U k=0;k<7;k++)if(active[k])table[0][6-k]=active[k]->size;
        Weight prefix{};
        for(U x=0;x<256;x++) {
            for(U k=0;k<7;k++)if(active[k])prefix[6-k]+=active[k]->n[x];
            ++prefix[7];
            table[x+1]=prefix;
        }
        require(read_mass(w.data(),sizeof(w),table.data(),sizeof(table),out.data(),sizeof(out),tag)==0,"dense kernel");
        // Check each channel allocation using an independent cumulative quotient.
        Dense oracle{};
        for(U j=0;j<8;j++)if(w[j]) {
            U previous=0;
            const U n=table[0][j];
            for(U x=0;x<256;x++) {
                U value=j==7 ? 1:active[6-j]->n[x];
                U next=previous+value;
                if(value) {
                    U low=(previous*w[j]+n/2)/n;
                    U high=(next*w[j]+n/2)/n;
                    oracle[x]+=high-low;
                }
                previous=next;
            }
            require(previous==n,"input row");
        }
        U sum=0,base=0;
        for(U x=0;x<256;x++) {
            require(oracle[x]>0,"positive");
            U factor=(tag==2 || tag==int(x>=128 && x<192))?1024:1;
            U z=oracle[x]*factor;
            require(out[x]==z,"dense coordinate");
            base+=oracle[x];
            sum+=z;
            ev[5]=std::min(ev[5],z);
            ev[6]=std::max(ev[6],z);
            ++ev[7];
        }
        require(base==total && out[256]==sum && sum<=1024*total,"sum");
    }
    Answer score(B y) const {
        Scalar p{1./256,1./256,1./256,1./256};
        for(U k=0;k<7 && active[k];k++) {
            const Counts& row=*active[k];
            for(U j=0;j<4;j++) {
                double z=mix[k][j];
                p[j]=(1-z)*p[j]+z*row.n[y]/row.size;
            }
        }
        for(U j=1;j<4;j++)if(tag!=2) {
            double valid=tag ? denom[j] : 1-denom[j];
            p[j]*=(tag==int(y>=128 && y<192) ? 1024.:1.)/(1024*valid+1-valid);
        }
        return {out[y],out[256],p[0],p[1],p[2],p[3]};
    }
};

int main(int argc,char** argv) try {
    require(argc==3,"usage");
    void* lib=dlopen(argv[2],RTLD_NOW|RTLD_LOCAL);
    require(lib!=nullptr,"load kernel");
    read_mass=reinterpret_cast<Kernel>(dlsym(lib,"read_mass"));
    require(read_mass!=nullptr,"resolve kernel");
    std::array<std::array<B,385>,16> text;
    require(std::fread(text.data(),1,sizeof(text),stdin)==sizeof(text) && std::getc(stdin)==EOF,"windows");
    std::ifstream records(argv[1],std::ios::binary);
    require(records.good(),"open");
    Evidence stats{0,0,0,total,0,total,0,0};
    std::vector<Answer> answers;
    auto run=[&](const B* data,int count,const B* pre=nullptr) {
        Cell c;
        if(pre)for(int i=0;i<64;i++)c.feed(pre[i]);
        for(int i=0;i<count;i++) {
            c.feed(data[i]);
            Weight w;
            records.read(reinterpret_cast<char*>(w.data()),sizeof(w));
            require(records.gcount()==sizeof(w),"short weight stream");
            c.issue(w,stats);
            answers.push_back(c.score(data[i+1]));
        }
    };
    for(auto& block:text) {
        run(block.data(),256);
        run(block.data()+256,128);
    }
    for(int i=0;i<16;i++) {
        auto b=text[i].data();
        run(b+64,320,b);
        run(b+64,320,text[(i+15)%16].data());
        run(b+64,320);
    }
    require(records.peek()==EOF && stats[0]==21504 && stats[7]==21504*256,"incomplete run");
    require(std::fwrite(stats.data(),sizeof(stats),1,stdout)==1,"receipt");
    require(std::fwrite(answers.data(),sizeof(Answer),answers.size(),stdout)==answers.size(),"results");
    return 0;
} catch(const std::exception& e) {
    std::fprintf(stderr,"%s\n",e.what());
    return 1;
}
