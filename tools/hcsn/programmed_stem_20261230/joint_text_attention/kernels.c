/* Internal fixed-shape microbenchmarks. Caller validates dtype/extent.
   No target-index gather in any attention branch. */
#include <stdint.h>
#include <math.h>
#include <stddef.h>

enum {T=64, L=8};
typedef struct {float kb,k2,z,v[L];} KV;
_Static_assert(sizeof(KV)==44, "F32-KV");
static int degree(unsigned x) {
    x=x-((x>>1)&85);
    x=(x&51)+((x>>2)&51);
    return (x+(x>>4))&15;
}
static uint64_t word(float a[L],int t,const float *coef) {
    uint64_t u=0;
    for (int l=0;l<L;l++) {
        float z=(a[l]-coef[10])/(coef[11]-coef[10]);
        const float r=coef[12];
        for(int h=0;h<L && h<=t;h++) {
            int bit=(z>0.5f);
            u|=((uint64_t)bit)<<(8*h+l);
            z=(z-(1.0f-r)*(float)bit)/r;
        }
    }
    return u;
}
static uint64_t projected(const KV *kv,int t,int n,float gamma) {
    const float ct=gamma*kv[t&(n-1)].z;
    uint64_t u=0;
    for(int h=0;h<L && h<=t;h++) {
        const float q=t-h;
        float sum=0.0f, v[L]={0.0f};
        for(int d=0;d<n && d<=t;d++) {
            const KV *s=&kv[(t-d)&(n-1)];
            /* Drop a common row constant before exp. */
            float weight=expf((2*q*s->kb-s->k2-q*q)+ct*s->z);
            sum+=weight;
            for(int j=0;j<L;j++) v[j]+=weight*s->v[j];
        }
        for(int j=0;j<L;j++) u|=((uint64_t)((v[j]/sum)>0.0f))<<(8*h+j);
    }
    return u;
}
static uint64_t compact(const uint8_t *bytes,int t,const float *table) {
    uint64_t u=0;
    int ct=degree(bytes[t&7]);
    for(int h=0;h<L && h<=t;h++) {
        float sum=0.0f, v[L]={0.0f};
        for(int d=0;d<L && d<=t;d++) {
            unsigned x=bytes[(t-d)&7];
            int j=degree(x);
            float weight=table[(h>d)? h-d:d-h]*table[8+9*ct+j];
            sum+=weight;
            for(int k=0;k<L;k++)v[k]+=weight*(float)(2*(int)((x>>k)&1)-1);
        }
        for(int k=0;k<L;k++) u|=((uint64_t)((v[k]/sum)>0.0f))<<(8*h+k);
    }
    return u;
}

/* Exact terminal sign shortcut. A positive denominator does not change
   the returned bit. Hoist the degree-dependent factors outside the heads. */
static uint64_t fast(const uint8_t *bytes,int t,const float *table) {
    uint64_t u=0;
    int ct=degree(bytes[t&7]);
    const float *radial[L], *vec[L];
    for(int d=0; d<L && d<=t; d++) {
        unsigned x=bytes[(t-d)&7];
        radial[d]=table+89+8*(ct*9+degree(x));
        vec[d]=table+89+648+8*x;
    }
    for(int h=0;h<L && h<=t;h++) {
        float v[L]={0.0f};
        for(int d=0;d<L && d<=t;d++) {
            float weight=radial[d][(h>d)? h-d:d-h];
            for(int k=0;k<L;k++)v[k]+=weight*vec[d][k];
        }
        for(int k=0;k<L;k++) u|=((uint64_t)(v[k]>0.0f))<<(8*h+k);
    }
    return u;
}

void replay(int mode,int every,int rows,const uint8_t *x,const float *coef,
            const float *table,float gamma,uint64_t *out,float *last,float *trace) {
    for(int i=0;i<rows;i++,x+=T) {
        if(mode==0 || mode==1) {
            float a[L],b[L];
            for(int j=0;j<L;j++){a[j]=.5f;b[j]=.5f;}
            for(int t=0;t<T;t++) {
                for(int j=0;j<L;j++) {
                    int v=(x[t]>>j)&1;
                    if(mode==0)b[j]=coef[v]*b[j]+coef[2+v]*a[j]+coef[4+v];
                    a[j]=coef[6+v]*a[j]+coef[8+v];
                    if(trace)trace[(i*T+t)*L+j]=a[j];
                }
                if(every || t==T-1)*out++=word(a,t,coef);
            }
            if(mode==0)for(int j=0;j<L;j++)last[i*L+j]=b[j];
        } else if(mode==2 || mode==3) {
            const int n=(mode==2)?T:L;
            KV kv[T];
            for(int t=0;t<T;t++) {
                KV *z=&kv[t&(n-1)];
                z->kb=t;z->k2=t*t;
                z->z=(float)degree(x[t])*.25f-1.0f;
                for(int j=0;j<L;j++)z->v[j]=2*((x[t]>>j)&1)-1;
                if(every || t==T-1)*out++=projected(kv,t,n,gamma);
            }
        } else if(mode==4 || mode==5) {
            uint8_t bytes[L];
            for(int t=0;t<T;t++) {
                bytes[t&7]=x[t];
                if(every || t==T-1)*out++=mode==4 ? compact(bytes,t,table):fast(bytes,t,table);
            }
        } else {
            uint64_t u=0;
            for(int t=0;t<T;t++) {
                u=(u<<8)|x[t];
                if(every || t==T-1)*out++=u;
            }
        }
    }
}
