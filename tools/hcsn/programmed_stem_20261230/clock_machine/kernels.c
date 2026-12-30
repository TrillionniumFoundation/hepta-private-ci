/* All pointer and table checks are made in the Python binding. Private benchmark kernels. */
#include <stdint.h>
#include <stddef.h>
#include <math.h>
#define K 27
#define Q (1u<<24)
typedef uint64_t (*lerp)(uint64_t,uint64_t,uint64_t);

static uint32_t publish(const uint32_t *s, const double *w){
    double sum=0;
    for(int m=0;m<K;++m) sum+=s[m]*w[m];
    double gain=sum/128.;
    return gain>65536. ? 65536u : (uint32_t)nearbyint(gain);
}

/* Exactly three edges per parent prefix, each invoking every HIA mode. */
uint64_t expand(const uint32_t *prev, uint32_t *next, uint32_t *gains, size_t n,
                const uint32_t *t, const double *w, lerp op){
    uint64_t calls=0;
    for(size_t i=0; i<n; ++i){
        for(size_t x=0;x<3;++x){
            size_t row=3*i+x;
            for(size_t m=0;m<K;++m){
                next[row*K+m]=(uint32_t)op(prev[i*K+m],x*(Q/2),t[m]);
                ++calls;
            }
            gains[row]=publish(next+row*K,w);
        }
    }
    return calls;
}

/* Algorithms use equal input and row-major sequence of batch outputs.
   State buffers have already been zeroed. */
void original(const uint8_t *xs,uint32_t *out,size_t n,size_t steps,
              const uint32_t *t,const double *w,lerp op,uint32_t *state){
    for(size_t k=0;k<steps;++k){
      for(size_t i=0;i<n;++i){
        uint32_t *s=state+i*K;
        const uint64_t b=(uint64_t)xs[k*n+i]*(Q/2);
        if(op){
            for(int m=0;m<K;++m) s[m]=(uint32_t)op(s[m],b,t[m]);
        }else{
            for(int m=0;m<K;++m) s[m]=(uint32_t)(((uint64_t)s[m]*(Q-t[m])+b*t[m])>>24);
        }
        out[k*n+i]=publish(s,w);
      }
    }
}

void packed(const uint8_t *xs, uint32_t *out, size_t n,size_t steps,
            const uint16_t *low, const uint8_t *hi,uint16_t *state){
    uint32_t base=0;
    for(size_t k=0;k<steps;++k){
        base=base*3+1;
        for(size_t i=0;i<n;++i){
            state[i]=(uint16_t)(3u*state[i]+xs[k*n+i]);
            uint32_t a=base+state[i];
            out[k*n+i]=low[a] | ((uint32_t)((hi[a>>3]>>(a&7))&1)<<16);
        }
    }
}

void minimal(const uint8_t *xs, uint32_t *out, size_t n,size_t steps,
             const uint32_t *offsets,const uint16_t *move, const uint32_t *gains,uint16_t *state){
    for(size_t k=0;k<steps;++k){
        uint32_t base=offsets[k], next=offsets[k+1];
        for(size_t i=0;i<n;++i){
            state[i]=move[(base+state[i])*3+xs[k*n+i]];
            out[k*n+i]=gains[next+state[i]];
        }
    }
}

void split(const uint8_t *xs, uint32_t *out, size_t n,size_t steps,
           const uint32_t *prefix,const uint32_t *suffix,const uint8_t *mask,uint16_t *state){
    uint32_t base=0, bp=0, bs=0;
    for(size_t k=0;k<steps;++k){
        base=base*3+1;
        if(k<5)bs=bs*3+1;
        else bp=bp*3+1;
        for(size_t i=0;i<n;++i){
            uint32_t v=3u*state[i]+xs[k*n+i];
            state[i]=(uint16_t)v;
            uint32_t a=base+v;
            uint32_t z=(prefix[bp+v/243]+suffix[bs+v%243]+7u)>>4;
            uint32_t gain=z+((mask[a>>3]>>(a&7))&1);
            out[k*n+i]=gain>65536u ? 65536u : gain;
        }
    }
}
