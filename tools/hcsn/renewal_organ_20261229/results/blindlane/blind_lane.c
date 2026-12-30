/* Static controls. No readout enters the update. Optional separate observation trace. */
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <math.h>

typedef struct { uint16_t gap, lane, value, denied; } Event;
typedef struct { float d,g,c,a,f; } Pulse;
typedef struct { float b,r; } State;
enum { LANES=64, Q24=14332386 };
static inline void step(State *x, const Pulse *p, unsigned n) {
    float b=x->b,r=x->r;
    for(unsigned t=0;t<n;t++) {
        b=p->d*b+p->g*r+p->c;
        r=p->a*r+p->f;
    }
    x->b=b; x->r=r;
}
static inline int read_fp(const State *x,const float *cut,int n,int N) {
    float y=6.0f*(x->b-.375f);
    int a=0,z=n;
    while(a<z){ int j=(a+z)/2; if(y>=cut[j]) z=j; else a=j+1; }
    return a==n ? 0 : (a%N)+1;
}
static inline int read_q(uint64_t u,const uint64_t *cut,int n,int N) {
    int a=0,z=n;
    while(a<z){ int j=(a+z)/2; if(u>=cut[j]) z=j; else a=j+1; }
    return a==n ? 0 : (a%N)+1;
}
/* arm 0 explicit counter; 1 Q38 overwrite; 2 physical; 3 leaky off-target; 4 global write; 5 countdown. */
int route(size_t total,int m,const Event *events,const Pulse *pulse,
          const float *thresholds,const uint64_t *qcuts,const uint8_t *limits,
          int N,unsigned highs,unsigned arm,uint16_t *observations,uint64_t *out) {
    if(m<1||m>LANES||arm>5||(N!=16&&N!=256)||highs>16)return 1;
    State cells[LANES];
    uint64_t units[LANES]={0};
    uint16_t tags[LANES]={0};
    for(int j=0;j<m;j++) {
        cells[j]=(State){.5f,.5f};
        if(arm>=2&&arm<5)step(cells+j,pulse+1,11);
    }
    for(size_t k=0;k<total;k++) {
        Event e=events[k];
        if(e.lane>=m||e.value>N+1||e.denied>1||e.gap>49)return 2;
        int v=e.value, admitted=!e.denied&&v<=N, j=e.lane;
        if(e.gap){
            for(int l=0;l<m;l++){
                if(arm==0) {
                    if(tags[l]) {
                        unsigned age=(tags[l]>>9)+e.gap;
                        tags[l]=age>limits[l]?0:(uint16_t)((age<<9)|(tags[l]&511u));
                    }
                } else if(arm==5) {
                    int t=(int)tags[l]-N*e.gap;
                    tags[l]=(uint16_t)(t>0?t:0);
                } else if(arm==1) {
                    for(int t=0;t<e.gap;t++) units[l]=(Q24*units[l])>>24;
                } else step(cells+l,pulse+2,e.gap);
            }
        }
        if(admitted) {
            if(arm==0)tags[j]=(uint16_t)v;
            else if(arm==5)tags[j]=v?(uint16_t)(N*limits[j]+v):0;
            else if(arm==1)units[j]=v ? (UINT64_C(1)<<36)-(v-1)*((UINT64_C(1)<<33)/N) : 0;
            else {
                unsigned duration=v?highs+1:11;
                if(arm==3)for(int l=0;l<m;l++)if(l!=j)step(cells+l,pulse+3,duration);
                int begin=arm==4?0:j,end=arm==4?m:j+1;
                for(int l=begin;l<end;l++){
                    if(v) { step(cells+l,pulse,highs);step(cells+l,pulse+3+v,1); }
                    else step(cells+l,pulse+1,11);
                }
            }
        }
        if(observations)for(int l=0;l<m;l++){
            int n=N*(limits[l]+1);
            int offset=0;
            observations[k*m+l]=arm==5?(tags[l]?((tags[l]-1)%N)+1:0):arm==0?(int)(tags[l]&511u):arm==1?
                read_q(units[l],qcuts+offset,n,N):read_fp(cells+l,thresholds+offset,n,N);
        }
    }
    for(int l=0;l<m;l++){
        if(arm==0||arm==5)out[l]=tags[l];
        else if(arm==1)out[l]=units[l];
        else memcpy(out+l,cells+l,sizeof(State));
    }
    return 0;
}

