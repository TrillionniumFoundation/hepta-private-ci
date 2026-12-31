// Standalone local numerical check. No device interface.
#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <limits>
#include <vector>
#ifdef __AVX2__
#include <immintrin.h>
#endif
using I=int32_t;
using L=int64_t;
using H=int16_t;
using R=int8_t;
constexpr L Q=1LL<<24;
constexpr L M=(Q+24)/25;
constexpr int LIMIT=2560;
static void require(bool b){if(!b)std::exit(2);}
static I input(){
    I n=0;
    require(std::fread(&n,sizeof(I),1,stdin)==1);
    return n;
}
struct Result{
    L ok=0,v=0,u=0,gap=0,choice=0;
    bool operator==(const Result&)const=default;
};
using Four=std::array<L,4>;
struct Filter{
    int n;
    std::array<I,4> bias;
    std::array<L,4> slack;
    std::vector<H> upper;
    std::vector<R> lower;
    Filter(int width,const std::vector<I>& base):
      n(width),upper(4*n),lower(4*n){
        require(n>0 && n<=LIMIT && n%16==0 && base.size()==4u*(n+1));
        for(int j=0;j<4;j++){
            L sum=0,high=0;
            for(int i=0;i<n;i++){
                L w=base[j*(n+1)+i];
                L h=(w+32)>>6,l=w-64*h;
                require(-24000<=h && h<=24000 && -32<=l && l<=31);
                upper[j*n+i]=H(h);
                lower[j*n+i]=R(l);
                sum+=std::abs(w);high+=std::abs(h);
            }
            bias[j]=base[j*(n+1)+n];
            require(sum<=(1LL<<31));
            slack[j]=64LL*2048*high;
        }
    }
};
static inline Result choose(const Four& raw,int mask){
    L first=0,second=0,index=4;
    for(int j=0;j<4;++j){
        if(!(mask&(1<<j)))continue;
        L score=raw[j];
        if(score>first){second=first;first=score;index=j;}
        else if(score>second)second=score;
    }
    L v=std::min(Q,first),gap=first-second;
    return {1,v,Q-v,gap,gap>=M?index:4};
}
static inline bool domain(L a){return a>=-4*Q && a<=4*Q;}
static inline L dot16(const H* w,const H* x,int n){
#ifdef __AVX2__
    __m256i acc0=_mm256_setzero_si256(),acc1=_mm256_setzero_si256();
    for(int i=0;i<n;i+=16){
        auto u=_mm256_loadu_si256(reinterpret_cast<const __m256i*>(w+i));
        auto v=_mm256_loadu_si256(reinterpret_cast<const __m256i*>(x+i));
        auto q=_mm256_madd_epi16(u,v);
        acc0=_mm256_add_epi64(acc0,_mm256_cvtepi32_epi64(_mm256_castsi256_si128(q)));
        acc1=_mm256_add_epi64(acc1,_mm256_cvtepi32_epi64(_mm256_extracti128_si256(q,1)));
    }
    L a[4];
    _mm256_storeu_si256(reinterpret_cast<__m256i*>(a),_mm256_add_epi64(acc0,acc1));
    return a[0]+a[1]+a[2]+a[3];
#else
    L total=0;
    for(int i=0;i<n;i++)total+=L(w[i])*x[i];
    return total;
#endif
}
static inline L reconstruct(const H* wh,const R* wr,const I* x,int n){
    L total=0;
    for(int i=0;i<n;i++)total+=L(64*I(wh[i])+wr[i])*x[i];
    return total;
}
static Result reference(const I* base,const I* x,int n,int mask){
    Four scores{};
    for(int j=0;j<4;j++){
        const I* w=base+j*(n+1);
        L dot=Q*w[n];
        for(int i=0;i<n;i++)dot+=L(w[i])*x[i];
        scores[j]=dot/Q;
        if(!domain(scores[j]))return {};
    }
    return choose(scores,mask);
}
static Result compact(const Filter& f,const I* x,int mask,I& count){
    const int n=f.n;
    alignas(32) H high[LIMIT];
    L norm=0;
#ifdef __AVX2__
    __m256i bad=_mm256_setzero_si256(),one=_mm256_set1_epi32(1);
    __m256i magnitudes=_mm256_setzero_si256();
    auto quantize=[&](const I* p){
        auto v=_mm256_loadu_si256(reinterpret_cast<const __m256i*>(p));
        auto h=_mm256_srai_epi32(_mm256_add_epi32(_mm256_srai_epi32(v,11),one),1);
        magnitudes=_mm256_add_epi32(magnitudes,_mm256_abs_epi32(h));
        auto exact=_mm256_srai_epi32(_mm256_slli_epi32(h,16),16);
        bad=_mm256_or_si256(bad,_mm256_xor_si256(h,exact));
        return h;
    };
    for(int i=0;i<n;i+=16){
        auto a=quantize(x+i),b=quantize(x+i+8);
        auto p=_mm256_permute4x64_epi64(_mm256_packs_epi32(a,b),0xd8);
        _mm256_store_si256(reinterpret_cast<__m256i*>(high+i),p);
    }
    bool safe=_mm256_testz_si256(bad,bad);
    I parts[8];
    _mm256_storeu_si256(reinterpret_cast<__m256i*>(parts),magnitudes);
    for(I v:parts)norm+=v;
#else
    bool safe=true;
    for(int i=0;i<n;i++){
        L h=(L(x[i])+2048)>>12;
        safe&=h>=-32768 && h<=32767;
        norm+=std::abs(h);
        high[i]=H(h);
    }
#endif
    L absolute=norm*4096+2048LL*n;
    Four scores{};
    for(int j=0;j<4;j++){
        const H* w=f.upper.data()+j*n;
        if(safe){
            L estimate=f.bias[j]*Q+262144*dot16(w,high,n);
            L radius=f.slack[j]+32*absolute;
            L lo=(estimate-radius)/Q,hi=(estimate+radius)/Q;
            if(domain(lo) && domain(hi)){
                if(!(mask&(1<<j)) || hi<=0)continue;
                if(lo==hi){scores[j]=lo;continue;}
            }
        }
        count++;
        scores[j]=(f.bias[j]*Q+reconstruct(w,f.lower.data()+j*n,x,n))/Q;
        if(!domain(scores[j]))return {};
    }
    return choose(scores,mask);
}
static volatile L sink=0;
int main(){
    int n=input(),cases=input(),repeats=input();
    require((n==1024||n==2048||n==2560)&&cases>=8&&cases<=1024&&repeats>=0&&repeats<=400);
    std::vector<I> base(4*(n+1)),xs(cases*n);
    for(I& w:base)w=input();
    for(I& v:xs)v=input();
    require(std::fgetc(stdin)==EOF);
    Filter f(n,base);
    for(int t=0;t<cases;t++)for(int m=0;m<16;m++){
        I c=0;
        Result a=reference(base.data(),xs.data()+t*n,n,m);
        Result b=compact(f,xs.data()+t*n,m,c);
        require(a==b);
        std::printf("%lld %lld %lld %lld %lld %d\n",(long long)b.ok,(long long)b.v,
                    (long long)b.u,(long long)b.gap,(long long)b.choice,c);
    }
    if(!repeats)return 0;
    auto run=[&](bool alternative){
        L acc=0;
        auto start=std::chrono::steady_clock::now();
        for(int z=0;z<repeats;z++)for(int t=0;t<8;t++)for(int m=0;m<16;m++){
            const I* v=xs.data()+t*n;
            I count=0;
            Result r=alternative?compact(f,v,m,count):reference(base.data(),v,n,m);
            acc+=r.ok+r.v+3*r.u+r.gap+r.choice;
        }
        auto stop=std::chrono::steady_clock::now();
        sink=acc;
        return std::chrono::duration_cast<std::chrono::nanoseconds>(stop-start).count();
    };
    for(int k=0;k<14;k++){
        auto a=run(k&1),b=run(!(k&1));
        if(k>=2)std::printf("%lld %lld\n",(long long)(k&1?b:a),(long long)(k&1?a:b));
    }
}
