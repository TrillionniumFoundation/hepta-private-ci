/* CPU replay of the same coefficients. Compile with -ffp-contract=off, not fast-math.
 * Only b and ready are retained. No prior outputs or ages in the recurrent state. */
#include <stdint.h>
#include <stddef.h>
#include <math.h>

enum {NWORDS=17696, NSMALL=272, NLONG=785, STRIDE=1089, RESET=30};
typedef struct { float b,r; } Physical;
typedef struct { float d,g,c,a,f; } Row;
typedef struct { int s,i,l,j; } Item;
typedef struct { uint8_t gap,op,value,denied; } Action;

static inline uint32_t pack(Item x) {
    return (uint32_t)x.s | ((uint32_t)x.i<<5) | ((uint32_t)x.l<<10) | ((uint32_t)x.j<<15);
}
static inline Item unpack(uint32_t x) {
    return (Item){x&31u, (x>>5)&31u, (x>>10)&31u, (x>>15)&63u};
}
static inline void clock_item(Item *x, int gap) {
    if (x->s && (x->i+=gap)>16) x->s=x->i=0;
    if (x->l && (x->j+=gap)>48) x->l=x->j=0;
}
static inline void update(Item *x, Action e) {
    if (e.op==1) { x->s=e.value; x->i=0; }
    else if (e.op==2) { x->l=e.value; x->j=0; }
}
static inline int entry(Item x) {
    if (!x.l) return x.s ? 16*x.i+x.s-1 : -1;
    int b=NSMALL+(x.l-1)*STRIDE;
    return b+(!x.j ? 16*x.i+x.s : 273+17*(x.j-1)+x.s);
}
static inline Item word(int n) {
    if (n<NSMALL) return (Item){1+n%16,n/16,0,0};
    int m=n-NSMALL,l=m/STRIDE+1,k=m%STRIDE;
    if (!k) return (Item){0,0,l,0};
    if (k<=NSMALL) return (Item){1+(k-1)%16,(k-1)/16,l,0};
    return (Item){(k-273)%17,0,l,1+(k-273)/17};
}
static inline int band(int age) {
    return age<17 ? age*NWORDS : 17*NWORDS+(age-17)*NLONG;
}
static inline int decode(float b, const float *tiles, Item *x) {
    const float y=6.0f*(b-0.375f);
    int lo=0,hi=49;
    while(lo<hi) {
        int mid=(lo+hi)/2;
        if (tiles[2*band(mid)]<=y) hi=mid; else lo=mid+1;
    }
    if (lo==49) { *x=(Item){0,0,0,0}; return 1; }
    int age=lo,start=band(age);
    lo=start; hi=band(age+1);
    while(lo<hi) {
        int mid=(lo+hi)/2;
        if (tiles[2*mid]<=y) lo=mid+1; else hi=mid;
    }
    if (lo<=start || !(y<=tiles[2*lo-1]))return 0;
    int n=lo-1-start;
    if (age<17) *x=word(n);
    else if (n==0) *x=(Item){0,0,0,0};
    else *x=(Item){0,0,1+(n-1)/49,(n-1)%49};
    clock_item(x,age);
    return 1;
}
static inline void steps(Physical *s,const Row *w,int n) {
    float b=s->b,r=s->r;
    while(n-->0) {
        b=w->d*b+w->g*r+w->c;
        r=w->a*r+w->f;
    }
    s->b=b; s->r=r;
}
/* The caller owns the weight and input arrays. References have fixed extents below. */
int run_dual(size_t n,const Action *events,uint32_t *out,Physical *trace,
             const Row *w,const float *tiles,int use_counter) {
    Physical state={.5f,.5f};
    uint32_t cache=0;
    steps(&state,w,RESET);
    for(size_t i=0;i<n;i++) {
        Action q=events[i];
        if(q.op>2 || q.value>16 || q.denied>1 || q.gap>49)return 1;
        if (use_counter) {
            Item x=unpack(cache);
            clock_item(&x,q.gap);
            if(!q.denied)update(&x,q);
            cache=out[i]=pack(x);
        } else {
            Item x;
            steps(&state,w+1,q.gap);
            if(!decode(state.b,tiles,&x))return 2;
            if(q.op && !q.denied) {
                update(&x,q);
                int address=entry(x);
                if(address>=NWORDS)return 3;
                steps(&state,w,RESET);
                if(address>=0) {
                    steps(&state,w+2,1);
                    steps(&state,w+address+2,1);
                }
                if(!decode(state.b,tiles,&x))return 4;
            }
            out[i]=pack(x);
        }
        if(trace)trace[i]=state;
    }
    return 0;
}
