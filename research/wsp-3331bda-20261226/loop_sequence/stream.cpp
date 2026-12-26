// Sparse MLP with a prefix statistic. No task logic and no stored checkpoint.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <vector>
using I = std::int32_t;

// Explicit reduced-precision tensor boundaries, not a native BF16 arithmetic claim.
static double bf16(double x) {
    float y = static_cast<float>(x);
    std::uint32_t u;
    std::memcpy(&u,&y,sizeof u);
    u += 32767u + ((u >> 16)&1u);
    u &= 0xffff0000u;
    std::memcpy(&y,&u,sizeof y);
    return y;
}

template<class T>
static void eval(const I* config, const I* prompt, const I* embed, const I* messages,
                 const I* first, const I* bias, const I* second, I* seq, I* stats) {
    int width=config[0], hidden=config[1], signal=config[2], inject=config[3];
    int output=config[4], end=config[5], rounds=config[6], offset=config[7];
    int len=config[8], limit=config[9], na=config[10], nb=config[11];
    bool divide=config[12], quant=config[13], suppress=config[14];
    std::vector<I> prefix(signal,0);
    std::vector<T> h(width), z(hidden), residual(width);
    int peak=0;
    auto watch=[&](T x) {
        if constexpr (std::is_same_v<T,I>) peak=std::max(peak,std::abs(x));
    };
    auto include=[&](int token) {
        for(int j=0;j<signal;j++) {
            prefix[j]+=messages[token*signal+j];
            watch(prefix[j]);
        }
    };
    for(int i=0;i<len-1;i++) include(prompt[i]);
    int token=prompt[len-1];
    for(int t=0;t<limit;t++) {
        include(token);
        for(int j=0;j<width;j++) h[j]=embed[token*width+j];
        for(int loop=0;loop<rounds;loop++) {
            for(int j=0;j<signal;j++) {
                T v=divide ? T(prefix[j])/T(len+t) : T(prefix[j]);
                h[inject+j]+=v;
                if (quant) h[inject+j]=T(bf16(h[inject+j]));
                watch(h[inject+j]);
            }
            std::fill(z.begin(),z.end(),0);
            for(int k=0;k<3*na;k+=3) {
                int i=first[k], j=first[k+1];
                T prod=h[i]*first[k+2];
                watch(prod);
                z[j]+=prod;
                watch(z[j]);
            }
            for(int j=0;j<hidden;j++) {
                if(quant) z[j]=T(bf16(bf16(z[j])+bias[j]));
                else z[j]+=bias[j];
                watch(z[j]);
                z[j]=std::max(T(0),z[j]);
            }
            std::fill(residual.begin(),residual.end(),0);
            for(int k=0;k<3*nb;k+=3) {
                int j=second[k+1];
                residual[j]+=z[second[k]]*second[k+2];
                watch(residual[j]);
            }
            for(int j=0;j<width;j++) {
                if (quant) h[j]=T(bf16(h[j]+bf16(residual[j])));
                else h[j]+=residual[j];
                watch(h[j]);
            }
        }
        int best=0;
        for(int j=1;j<output-int(suppress);j++) if(h[offset+j]>h[offset+best]) best=j;
        // Inert prompt and state symbols have output bias -1.
        if (h[offset+best] < -1) best=end+1;
        seq[t]=best;
        stats[0]=t+1;
        stats[1]=peak;
        if (best==end || best>end) break;
        token=best;
    }
}

extern "C" void forward(const I* config,const I* prompt,const I* embed,const I* messages,
                        const I* first,const I* bias,const I* second,I* seq,I* stats) {
    if (config[15]) eval<I>(config,prompt,embed,messages,first,bias,second,seq,stats);
    else eval<double>(config,prompt,embed,messages,first,bias,second,seq,stats);
}
