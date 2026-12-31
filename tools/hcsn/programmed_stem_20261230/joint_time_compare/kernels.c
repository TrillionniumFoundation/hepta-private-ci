/* One precision per build. Traces are dynamically stateful, not optimized. */
#include <stddef.h>
#include <stdint.h>
#include <math.h>
#ifdef SINGLE
typedef float R;
#define EXP expf
#define EXPM1 expm1f
#define LOG logf
#define LOG2 log2f
#else
typedef double R;
#define EXP exp
#define EXPM1 expm1
#define LOG log
#define LOG2 log2
#endif

enum { L=15, NIL=15 };
typedef struct { R lam,eq,steady,couple,dt; } Atom;
typedef struct { R pa,pb,g; } Coef;

static inline Coef rates(Atom z, R alpha) {
    R dt=alpha*z.dt;
    R a=-EXPM1(-z.lam*dt), b=-EXPM1(-(R).75*dt);
    R gap=z.lam-(R).75, u=gap<0?-gap:gap;
    R m=z.lam<(R).75?z.lam:(R).75;
    R g=z.couple*EXP(-m*dt)*(u==0?dt:-EXPM1(-u*dt)/u);
    Coef q={a,b,g};
    return q;
}
void compile_rates(int K,const Atom *table,const R *alpha,Coef *bank){
    for(int t=0;t<L;t++)for(int k=0;k<K;k++)bank[t*K+k]=rates(table[t],alpha[k]);
}
/* mode 0 full HCSN (ready and boundary), 1 direct ready, 2 compensated ready. */
void build_bank(int n,const uint8_t *tokens,int K,const Atom *table,const Coef *bank,
                int mode,R *state) {
    R *a=state,*b=state+K;
    for(int k=0;k<K;k++){a[k]=(R).5;if(mode!=1)b[k]=mode==0?(R).375:0;}
    for(int i=0;i<n;i++){
        int t=tokens[i]; if(t==NIL)continue;
        Atom z=table[t];const Coef *q=bank+t*K;
        if(mode==0){
            for(int k=0;k<K;k++){
                b[k]+=q[k].pb*(z.steady-b[k])+q[k].g*(a[k]-z.eq);
                a[k]+=q[k].pa*(z.eq-a[k]);
            }
        } else if(mode==1) {
            for(int k=0;k<K;k++)a[k]+=q[k].pa*(z.eq-a[k]);
        } else {
            for(int k=0;k<K;k++){
                R inc=q[k].pa*(z.eq-a[k])-b[k], y=a[k]+inc;
                b[k]=(y-a[k])-inc;a[k]=y;
            }
        }
    }
}
void query_bank(int K,const R *state,int m,const R *alpha,R *out) {
    for(int j=0;j<m;j++){
        R p=(LOG2(alpha[j])+10)*(R)(K-1)/(R)14;
        int k=(int)p;
        if(k<0)out[j]=state[0];
        else if(k>=K-1)out[j]=state[K-1];
        else out[j]=state[k]+(p-k)*(state[k+1]-state[k]);
    }
}
/* Compact key/value cache. The event identity also indexes both the
   equilibrium value and the duration-dependent key. It is sufficient to
   recover continuous relative positions by a reverse cumulative sum. */
int build_cache(int n,const uint8_t *tokens,int cap,uint8_t *cache){
    for(int i=0;i<n;i++)cache[i%cap]=tokens[i];
    return n<cap?n:cap;
}
static const uint32_t ticks[5]={1,16,256,2048,16384};
int build_runs(int n,const uint8_t *tokens,uint8_t *keys,uint32_t *spans) {
    int m=0;
    for(int i=0;i<n;i++){
        if(tokens[i]==NIL)continue;
        int k=tokens[i]/5;
        if(!m||keys[m-1]!=k){keys[m]=(uint8_t)k;spans[m++]=0;}
        spans[m-1]+=ticks[tokens[i]%5];
    }
    return m;
}
void query_runs(int r,const uint8_t *keys,const uint32_t *spans,const Atom *table,
                int m,const R *alpha,R *out) {
    for(int j=0;j<m;j++){
        R a=(R).5;
        for(int i=0;i<r;i++){
            Atom z=table[5*keys[i]];
            R h=(R)spans[i]/8192;
            a+=(-EXPM1(-alpha[j]*z.lam*h))*(z.eq-a);
        }
        out[j]=a;
    }
}
static inline void plus_kahan(R *y,R *carry,R x) {
    R delta=x-*carry,tmp=*y+delta;
    *carry=(tmp-*y)-delta;*y=tmp;
}
/* mode 0 QK softmax, 1 tail truncation, 2 direct replay, 3 compensated QK.
   Query must be external. No fitting and no stored answer for alpha. */
void query_cache(int n,const uint8_t *cache,int cap,const Atom *table,
                 int m,const R *alpha,int mode,R *out) {
    for(int j=0;j<m;j++) {
        R weight[L];
        for(int t=0;t<L;t++) {
            R gain=-EXPM1(-alpha[j]*(table[t].lam*table[t].dt));
            weight[t]=mode==2?gain:LOG(gain);
        }
        int start=n>cap?n-cap:0;
        if(mode==2){
            R a=(R).5;
            for(int i=start;i<n;i++){
                int t=cache[i%cap];if(t==NIL)continue;
                a+=weight[t]*(table[t].eq-a);
            }
            out[j]=a;continue;
        }
        R age=0,num=0,den=0,ca=0,cn=0,cd=0;
        for(int i=n-1;i>=start;i--){
            int t=cache[i%cap];if(t==NIL)continue;
            R logit=weight[t]-alpha[j]*age; /* sparse Q dot K */
            R mass=EXP(logit);
            if(mode==3){
                plus_kahan(&num,&cn,mass*table[t].eq);
                plus_kahan(&den,&cd,mass);
                plus_kahan(&age,&ca,table[t].lam*table[t].dt);
            } else {
                num+=mass*table[t].eq;den+=mass;
                age+=table[t].lam*table[t].dt;
            }
            if(mode==1 && alpha[j]*age>=20)break;
        }
        R tail=EXP(-alpha[j]*age);
        out[j]=(num+(R).5*tail)/(den+tail);
    }
}
