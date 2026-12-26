// Exact lower value iteration on the two archived 112-bit transition laws.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstring>
#include <gmpxx.h>
#include <stdexcept>
#include <vector>

namespace {
using word=__uint128_t;
using byte=std::uint8_t;
using Prob=std::vector<word>;
constexpr word S=word(1)<<112;
constexpr std::uint64_t D=10000000000ULL;
constexpr int K=535,M=16,N=63,L=571,R=2*K,W=2*K+1;
struct Block {word low; word high;};
static_assert(sizeof(Block)==32);

void check(bool ok){if(!ok) throw std::runtime_error("bad transition");}

mpz_class pack(const Prob& data) {
    std::vector<Block> digits(data.size());
    for(std::size_t i=0;i<data.size();i++) digits[i].low=data[i];
    mpz_class n;
    mpz_import(n.get_mpz_t(),digits.size(),-1,sizeof(Block),-1,0,digits.data());
    return n;
}

struct Kernel {
    mpz_class factor;
    Kernel(const byte* bytes,bool reverse) {
        Prob weights(2*R+1);
        std::memcpy(weights.data(),bytes,sizeof(word)*weights.size());
        word count=0;
        for(const word p:weights){check(p<=S && count<=S-p); count+=p;}
        if(reverse) std::reverse(weights.begin(),weights.end());
        factor=pack(weights);
    }
    Prob multiply(const Prob& mass,int offset,int length) const {
        // Each product coefficient is <= 64*S*S < 2^231, so digits never carry.
        const mpz_class value=factor*pack(mass);
        std::vector<Block> parts(mass.size()+2*R+1);
        check(mpz_sizeinbase(value.get_mpz_t(),2)<=parts.size()*256);
        std::size_t n=0;
        mpz_export(parts.data(),&n,-1,sizeof(Block),-1,0,value.get_mpz_t());
        check(n<=parts.size() && offset>=0 && std::size_t(offset+length)<=parts.size());
        Prob out(length);
        for(int j=0;j<length;j++){
            const auto item=parts[offset+j];
            check(item.high<(word(1)<<104));
            out[j]=(item.high<<16)+(item.low>>112);
        }
        return out;
    }
};

word blend(word base,word peak,std::uint64_t q){
    check(base<=peak && peak<=N*S && q<=D);
    // The direct product of numerator q and a 118-bit value would overflow.
    const word delta=peak-base;
    return base+(delta/D)*q+((delta%D)*q)/D;
}

word recurse(bool duration,const byte* actions,const byte* left,const byte* right,
             std::uint64_t q,byte* choice){
    Kernel a(left,!duration),b(right,!duration);
    const int width=duration?L:W;
    const int horizon=duration?N:M;
    Prob v(width,0);
    if(!duration){
        for(int k=0;k<W;k++){
            const int z=actions[M*W+k];
            check(z==0 || z==2);
            v[k]=z==2?S:0;
        }
    }
    for(int step=0;step<horizon;step++){
        Prob extended(R,duration?v[0]:0);
        extended.insert(extended.end(),v.begin(),v.end());
        if(!duration) extended.insert(extended.end(),R,S);
        const auto u=a.multiply(extended,2*R,width);
        const auto w=b.multiply(extended,2*R,width);
        const word peak=duration?v[0]:S;
        for(int k=0;k<width;k++){
            const int act=duration?1:actions[(M-1-step)*W+k];
            check(act>=0 && act<=2);
            if(act!=1) v[k]=(act==2?S:0);
            else {
                choice[step*width+k]=byte(w[k]>u[k]);
                v[k]=(duration?S:0)+blend(std::max(u[k],w[k]),peak,q);
            }
        }
        if(duration){
            check(v[0]<=S*word(step+1));
            for(int j=1;j<width;j++) check(v[j]<=v[j-1]);
        }
    }
    return v[duration?0:K];
}
}

extern "C" int maximize(int duration,const byte* actions,int size,const byte* left,const byte* right,
                        int bytes,std::uint64_t q,byte* choices,int length,byte* out) {
    try {
        const std::uint16_t one=1;
        check(*reinterpret_cast<const byte*>(&one)==1);
        check((duration==0 || duration==1) && actions && left && right && choices && out);
        check(size==(M+1)*W && bytes==int(sizeof(word)*(2*R+1)) && q<=D);
        check(length==(duration?N*L:M*W));
        std::memset(choices,0,length);
        const word value=recurse(duration,actions,left,right,q,choices);
        std::memcpy(out,&value,sizeof(word));
        return 0;
    } catch (...) {return 1;}
}
