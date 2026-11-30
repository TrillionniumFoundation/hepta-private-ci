/* Row-oriented exact one-tick reference and reverse-mode dyadic composition.
   The caller allocates workspaces per call; both entry points include these costs. */
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#ifndef HCSN_REAL
#define HCSN_REAL double
#endif
typedef HCSN_REAL real_t;

static void vecmul(const real_t *x, const real_t *a, real_t *y, int d) {
    memset(y, 0, d*sizeof(*y));
    for (int i=0; i<d; ++i)
        for (int j=0; j<d; ++j)
            y[j] += x[i]*a[i*d+j];
}

static void pull(const real_t *x, const real_t *a, const real_t *g,
                 real_t *gx, real_t *ga, int d) {
    for (int i=0; i<d; ++i) {
        real_t v=0;
        for (int j=0; j<d; ++j) {
            v += a[i*d+j]*g[j];
            ga[i*d+j] += x[i]*g[j];
        }
        gx[i]=v;
    }
}

int dense_train(const int32_t *symbol, int n, int regimes, int d, const real_t *mat,
                const real_t *x0, const real_t *bar, real_t *out, real_t *gx, real_t *gm) {
    if(n<1 || regimes<1 || d<1)return -2;
    for(int t=0;t<n;++t)if(symbol[t]<0 || symbol[t]>=regimes)return -2;
    real_t *states=malloc((size_t)(n+1)*d*sizeof(real_t));
    real_t *grad=malloc(2*(size_t)d*sizeof(real_t));
    if (!states || !grad) {free(states); free(grad); return -1;}
    memcpy(states,x0,d*sizeof(real_t));
    for(int t=0;t<n;++t)
        vecmul(states+(size_t)t*d, mat+(size_t)symbol[t]*d*d,states+(size_t)(t+1)*d,d);
    memcpy(out,states+(size_t)n*d,d*sizeof(real_t));
    memcpy(grad,bar,d*sizeof(real_t));
    memset(gm,0,(size_t)regimes*d*d*sizeof(real_t));
    real_t *current=grad,*next=grad+d;
    for(int t=n-1;t>=0;--t) {
        int s=symbol[t];
        pull(states+(size_t)t*d,mat+(size_t)s*d*d,current,next,gm+(size_t)s*d*d,d);
        real_t *tmp=current;current=next;next=tmp;
    }
    memcpy(gx,current,d*sizeof(real_t));
    free(states); free(grad); return 0;
}

int runs(const int32_t *symbol,int n,int32_t *keys,int32_t *lengths) {
    int count=0;
    for(int t=0;t<n;++t){
        if(count && keys[count-1]==symbol[t]) ++lengths[count-1];
        else {keys[count]=symbol[t];lengths[count]=1;++count;}
    }
    return count;
}

static void square(const real_t *a,real_t *out,int d) {
    for(int i=0;i<d;++i) vecmul(a+(size_t)i*d,a,out+(size_t)i*d,d);
}

static void square_pull(const real_t *a,const real_t *g,real_t *target,int d) {
    /* d(A*A) = dA*A + A*dA. */
    for(int i=0;i<d;++i)for(int k=0;k<d;++k)for(int j=0;j<d;++j) {
        target[i*d+k] += g[i*d+j]*a[k*d+j];
        target[k*d+j] += a[i*d+k]*g[i*d+j];
    }
}

int jump_train(const int32_t *keys,const int32_t *lengths,int count,int regimes,int d,
               const real_t *mat,const real_t *x0,const real_t *bar,
               real_t *out,real_t *gx,real_t *gm) {
    if(count<1 || regimes<1 || d<1)return -2;
    for(int r=0;r<count;++r)if(keys[r]<0||keys[r]>=regimes||lengths[r]<1)return -2;
    int *levels=calloc(regimes,sizeof(int));
    if(!levels)return -1;
    size_t blocks=0,max_level=0,dd=(size_t)d*d;
    for(int r=0;r<count;++r) {
        int k=0;
        for(int n=lengths[r];n>0;n>>=1){blocks+=n&1;++k;}
        if(k>levels[keys[r]]) levels[keys[r]]=k;
        if((size_t)k>max_level) max_level=k;
    }
    size_t slots=(size_t)regimes*max_level;
    real_t *powers=calloc(slots*dd,sizeof(real_t)),*gp=calloc(slots*dd,sizeof(real_t));
    real_t *states=malloc((blocks+1)*d*sizeof(real_t)),*grad=malloc(2*(size_t)d*sizeof(real_t));
    int *tape=malloc(blocks*sizeof(int));
    if(!powers||!gp||!states||!grad||!tape){
        free(levels);free(powers);free(gp);free(states);free(grad);free(tape);return -1;
    }
    for(int s=0;s<regimes;++s)if(levels[s]){
        size_t base=(size_t)s*max_level;
        memcpy(powers+base*dd,mat+(size_t)s*dd,dd*sizeof(real_t));
        for(int k=1;k<levels[s];++k)
            square(powers+(base+k-1)*dd,powers+(base+k)*dd,d);
    }
    size_t step=0;
    memcpy(states,x0,d*sizeof(real_t));
    for(int r=0;r<count;++r) {
        for(int n=lengths[r],k=0;n>0;n>>=1,++k)if(n&1){
            int slot=keys[r]*max_level+k;
            tape[step]=slot;
            vecmul(states+step*d,powers+(size_t)slot*dd,states+(step+1)*d,d);
            ++step;
        }
    }
    memcpy(out,states+step*d,d*sizeof(real_t));
    memcpy(grad,bar,d*sizeof(real_t));
    real_t *current=grad,*next=grad+d;
    while(step>0){
        --step;
        int slot=tape[step];
        pull(states+step*d,powers+(size_t)slot*dd,current,next,gp+(size_t)slot*dd,d);
        real_t *tmp=current;current=next;next=tmp;
    }
    memset(gm,0,(size_t)regimes*dd*sizeof(real_t));
    for(int s=0;s<regimes;++s)if(levels[s]){
        size_t base=(size_t)s*max_level;
        for(int k=levels[s]-1;k>0;--k)
            square_pull(powers+(base+k-1)*dd,gp+(base+k)*dd,gp+(base+k-1)*dd,d);
        memcpy(gm+(size_t)s*dd,gp+base*dd,dd*sizeof(real_t));
    }
    memcpy(gx,current,d*sizeof(real_t));
    free(levels);free(powers);free(gp);free(states);free(grad);free(tape);return 0;
}

int dense_forward(const int32_t *sym,int n,int d,const real_t *mat,
                  const real_t *init,real_t *out) {
    if(n<1 || d<1)return -2;
    for(int i=0;i<n;++i)if(sym[i]<0||sym[i]>=3)return -2;
    real_t *buf=malloc(2*(size_t)d*sizeof(real_t));
    if(!buf)return -1;
    real_t *x=buf,*y=buf+d;
    memcpy(x,init,d*sizeof(real_t));
    for(int i=0;i<n;++i) {
        vecmul(x,mat+(size_t)sym[i]*d*d,y,d);
        real_t *tmp=x;x=y;y=tmp;
    }
    memcpy(out,x,d*sizeof(real_t));
    free(buf);return 0;
}

int jump_forward(const int32_t *keys,const int32_t *lengths,int count,int d,
                 const real_t *mat,const real_t *init,real_t *out) {
    if(count<1 || d<1)return -2;
    for(int r=0;r<count;++r)if(keys[r]<0||keys[r]>=3||lengths[r]<1)return -2;
    int levels[3]={0,0,0}, largest=0;
    for(int r=0;r<count;++r){
        int k=0;
        for(int n=lengths[r];n;n>>=1)++k;
        if(k>levels[keys[r]])levels[keys[r]]=k;
        if(k>largest)largest=k;
    }
    size_t dd=(size_t)d*d;
    real_t *p=malloc(3*(size_t)largest*dd*sizeof(real_t));
    real_t *buf=malloc(2*(size_t)d*sizeof(real_t));
    if(!p||!buf){free(p);free(buf);return -1;}
    for(int s=0;s<3;++s)if(levels[s]){
        real_t *base=p+(size_t)s*largest*dd;
        memcpy(base,mat+s*dd,dd*sizeof(real_t));
        for(int k=1;k<levels[s];++k)square(base+(k-1)*dd,base+k*dd,d);
    }
    real_t *x=buf,*y=buf+d;
    memcpy(x,init,d*sizeof(real_t));
    for(int r=0;r<count;++r) {
        for(int n=lengths[r],k=0;n;n>>=1,++k)if(n&1){
            vecmul(x,p+((size_t)keys[r]*largest+k)*dd,y,d);
            real_t *tmp=x;x=y;y=tmp;
        }
    }
    memcpy(out,x,d*sizeof(real_t));
    free(p);free(buf);return 0;
}
