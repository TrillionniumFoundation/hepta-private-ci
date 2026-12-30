/* Ordered frame events. No external state, labels, or fitted parameters.
   All offsets are validated by event_retrieve.py and fit into signed int32. */
#include <stdint.h>
#include <math.h>
#include <stdlib.h>

struct edge { int at; double energy; };
static int descending(const void *x, const void *y) {
    const struct edge *a=x,*b=y;
    if (a->energy!=b->energy) return a->energy>b->energy ? -1:1;
    return a->at-b->at;
}

/* A clip emits one representative per retained run. outpos includes padding
   for ceil(raw_count / stride), removed in the Python wrapper. */
void pack_events(const float *X, const int32_t *P, const int32_t *outpos,
                 int count, double h, int workers,
                 float *Y, int32_t *starts, int32_t *ends, int32_t *counts) {
#pragma omp parallel for num_threads(workers) schedule(dynamic,64)
    for (int k=0;k<count;++k) {
        const int n=P[k+1]-P[k], cap=outpos[k+1]-outpos[k];
        const float *x=X+20*(int64_t)P[k];
        int use[n+1]; struct edge edges[n];
        use[0]=use[n]=1;
        int size=0;
        for(int i=1;i<n;++i) {
            double d=0;
            for(int u=0;u<20;++u) {
                double v=(double)x[20*i+u]-x[20*(i-1)+u];
                d+=v*v;
            }
            use[i]=0;
            if(d>h*h) edges[size++]=(struct edge){i,d};
        }
        counts[k]=size+1;
        if(size>=cap) qsort(edges,(size_t)size,sizeof(struct edge),descending);
        for(int i=0;i<size && i<cap-1;++i) use[edges[i].at]=1;
        int start=0,p=outpos[k];
        for(int i=1;i<=n;++i) {
            if(!use[i]) continue;
            double tmp[20]={0},ss=0;
            for(int j=start;j<i;++j)
                for(int u=0;u<20;++u) tmp[u]+=x[20*j+u];
            for(int u=0;u<20;++u) ss+=tmp[u]*tmp[u];
            double len=sqrt(ss);
            for(int u=0;u<20;++u) Y[20*(int64_t)p+u]=(float)(len>0 ? tmp[u]/len:0.);
            starts[p]=start;ends[p++]=i;
            start=i;
        }
    }
}

/* min over alignments of the maximum local dissimilarity. Keep the first
   endpoint and prefer diagonal, vertical, horizontal predecessor in that order. */
static inline float dissimilarity(const float *a, const float *b) {
    float t[4]={0};
    for(int k=0;k<20;k+=4)
        for(int u=0;u<4;++u) t[u]+=a[k+u]*b[k+u];
    float d=1.f-((t[0]+t[1])+(t[2]+t[3]));
    return d>0?d:0;
}
static void search(const float *X, const int32_t *P, const float *Y,
                  const int32_t *Q, int count, int width, int workers,
                  float *D, int32_t *A, int32_t *B,
                  float *SD, int32_t *SA, int32_t *SB) {
#pragma omp parallel for num_threads(workers) schedule(dynamic,64)
    for(int pair=0;pair<count*width;++pair) {
        int x=pair/width,y=pair%width;
        const float *a=X+20*(int64_t)P[x], *b=Y+20*(int64_t)Q[y];
        int n=P[x+1]-P[x],m=Q[y+1]-Q[y];
        float v[n+1],add[n+1]; int s[n+1],src[n+1];
        for(int j=0;j<=n;++j){v[j]=add[j]=0;s[j]=src[j]=j;}
        for(int i=0;i<m;++i) {
            float dia=v[0],left=1e8f;
            int origin=s[0],source=0;
            float ad=add[0],al=1e8f;int ao=src[0],as=0;
            v[0]=left;add[0]=al;
            for(int j=1;j<=n;++j) {
                float top=v[j],best=dia;
                int old=s[j],from=origin;
                if(top<best){best=top;from=old;}
                if(left<best){best=left;from=source;}
                float local=dissimilarity(b+20*i,a+20*(j-1));
                v[j]=left=local>best?local:best;
                s[j]=source=from;
                dia=top;origin=old;
                /* Same one dot product, two independent recurrences. */
                if(SD) {
                    float u=add[j],sum=ad;
                    int t=src[j],begin=ao;
                    if(u+.14f<sum){sum=u+.14f;begin=t;}
                    if(al+.14f<sum){sum=al+.14f;begin=as;}
                    add[j]=al=sum+local;
                    src[j]=as=begin;
                    ad=u;ao=t;
                }
            }
        }
        int win=1;
        for(int j=2;j<=n;++j) if(v[j]<v[win]) win=j;
        D[pair]=v[win];A[pair]=s[win];B[pair]=win;
        if(SD) {
            int k=1;
            for(int j=2;j<=n;++j)if(add[j]<add[k]) k=j;
            SD[pair]=add[k]/m;SA[pair]=src[k];SB[pair]=k;
        }
    }
}

void event_search(const float *X,const int32_t *P,const float *Y,const int32_t *Q,
                  int count,int width,int workers,float *D,int32_t *A,int32_t *B) {
    search(X,P,Y,Q,count,width,workers,D,A,B,NULL,NULL,NULL);
}
void event_dual(const float *X,const int32_t *P,const float *Y,const int32_t *Q,
                int count,int width,int workers,float *D,int32_t *A,int32_t *B,
                float *SD,int32_t *SA,int32_t *SB) {
    search(X,P,Y,Q,count,width,workers,D,A,B,SD,SA,SB);
}
