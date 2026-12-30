/* Shared, serial, incremental F64 kernels. No dense attention matrix. */
#define _POSIX_C_SOURCE 200809L
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define D 16
#define W 128
#define U 65536
#define NOINLINE __attribute__((noinline,noclone))
typedef struct { double x,id,v,q; } Token;
typedef struct { double b,a; } Cell;
typedef struct { Cell s; double previous; } Filter;
typedef struct { double k[D], v; } KV;
typedef struct { Cell pos[D], neg[D]; double mode[D]; } Shared;
typedef enum { FRONT, MODE, COLLAPSED, FULL, WINDOW, FIR,
               KVALL, KVWIN, LINEAR, HCSN, ADDRESS, SLOT, FUSED, SCAN } Kind;

static volatile double sink;
static double gain,decay,delta,anchor;
static Cell constants[2][3];
static double ns(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC_RAW,&t)) abort();
    return 1.e9*t.tv_sec + t.tv_nsec;
}
static long peak_kib(void) {
    FILE *f=fopen("/proc/self/status","r");
    if(!f) return -1;
    long n=-1;
    char buf[256];
    while(fgets(buf,sizeof buf,f))
        if(sscanf(buf,"VmHWM: %ld kB",&n)==1) break;
    fclose(f);
    return n;
}
static Cell advance(Cell initial, double x) {
    const double z=.825-x,y=fmax(z,0.),e=exp(-y),v=-expm1(-y);
    const double c=v*v*((469./2474)*(2+e)+(2944./11133)*(3+2*e+e*e))
                      +(640./3711)*(y*e*e*e*e-v);
    const double p=(1+3*y)*exp(-3*y);
    const double h=z>=0 ? (.625+.5*y)*e*e : 1-.375*exp(2*z);
    const double lam=.5+h,eq=.5/lam,dt=2.;
    const double steady=(3*fmin(1.,fmax(0.,c))+9*p+4*eq*h)/16;
    const double w=fabs(lam-.75)*dt;
    const double ratio=w==0 ? 1. : -expm1(-w)/w;
    const double g=.1875*h*dt*exp(-fmin(lam,.75)*dt)*ratio;
    return (Cell){initial.b+(-expm1(-.75*dt))*(steady-initial.b)+g*(initial.a-eq),
                  initial.a+(-expm1(-lam*dt))*(eq-initial.a)};
}

/* Relative-position softmax uses an implicit position key and a null token.
   The value projection is identity. Scores are finite and non-positive. */
static NOINLINE double append(Kind k, Filter *s, int i, double x, double *cache,
                              const double *table) {
    s->s=advance(s->s,x);
    double b=s->s.b;
    if(k==FRONT) return b;
    if(k==MODE || k==COLLAPSED) {
        s->previous=decay*s->previous+gain*b;
        return s->previous;
    }
    if(k==FIR) {
        cache[i]=b;
        double out=0.;
        for(int j=0;j<=i;++j) out+=table[j]*cache[i-j];
        return out;
    }
    int win=k==WINDOW;
    int len=win && i+1>W ? W : i+1;
    cache[win ? i%W : i]=b;
    double num=0.,den=exp(-delta*len);
    for(int j=0;j<len;++j) {
        double p=gain*exp(-delta*j);
        num+=p*cache[win ? (i-j)%W : i-j];
        den+=p;
    }
    return num/den;
}

static double signbit_at(unsigned id,int j) {
    return ((id>>j)&1U) ? 1.:-1.;
}
static inline Cell apply_fixed(Cell v,int positive) {
    const Cell *c=constants[positive];
    return (Cell){c[0].b+(c[1].b-c[0].b)*v.b+(c[2].b-c[0].b)*v.a,
                  c[0].a+(c[2].a-c[0].a)*v.a};
}
static NOINLINE void store_value(Kind k, void *buf, int i,unsigned id,double value) {
    if(k==ADDRESS) ((int8_t*)buf)[id]=(int8_t)value;
    else if(k==SLOT) ((Cell*)buf)[id]=advance((Cell){.375,1.},.6*value);
    else if(k==SCAN) ((uint32_t*)buf)[i]=(id<<1)|(value>0);
    else if(k==LINEAR) {
        for(int j=0;j<D;++j) ((double*)buf)[j]+=value*signbit_at(id,j);
    } else if(k==HCSN || k==FUSED) {
        /* Only two possible drives. Channels store both polarities. */
        Shared *s=buf;
        for(int j=0;j<D;++j) {
            double x=.6*value*signbit_at(id,j);
            s->pos[j]=k==HCSN ? advance(s->pos[j],x):apply_fixed(s->pos[j],x>0);
            s->neg[j]=k==HCSN ? advance(s->neg[j],-x):apply_fixed(s->neg[j],x<0);
            s->mode[j]=decay*s->mode[j]+gain*(s->pos[j].b-s->neg[j].b);
        }
    } else {
        KV *p=(KV*)buf+(k==KVWIN ? i%W:i);
        for(int j=0;j<D;++j) p->k[j]=signbit_at(id,j);
        p->v=value;
    }
}

static NOINLINE double recall(Kind k,const void *buf,int n,unsigned id,int *hit) {
    *hit=1;
    if(k==ADDRESS) return ((const int8_t*)buf)[id];
    if(k==SLOT) return ((const Cell*)buf)[id].b>anchor ? 1.:-1.;
    if(k==SCAN) {
        const uint32_t *p=buf;
        for(int j=0;j<n;++j)
            if((p[j]>>1)==id) return (p[j]&1) ? 1.:-1.;
        *hit=0;
        return 0.;
    }
    if(k==HCSN || k==FUSED || k==LINEAR) {
        const double *z=k!=LINEAR ? ((const Shared*)buf)->mode : buf;
        double out=0.;
        for(int j=0;j<D;++j) out+=z[j]*signbit_at(id,j);
        return out;
    }
    const KV *p=buf;
    double a[D],num=0.,den=0.;
    for(int j=0;j<D;++j) a[j]=signbit_at(id,j);
    const int m=(k==KVWIN && n>W) ? W:n;
    *hit=0;
    for(int i=0;i<m;++i) {
        double dot=0.;
        for(int j=0;j<D;++j) dot+=a[j]*p[i].k[j];
        /* All logits shifted by the same upper bound. */
        const double factor=exp(8.*(dot-D));
        *hit|=dot==D;
        num+=factor*p[i].v;
        den+=factor;
    }
    return num/den;
}

static size_t bytes(Kind k,int n) {
    switch(k) {
        case FULL: case FIR: return sizeof(double)*n;
        case WINDOW: return sizeof(double)*W;
        case KVALL: return sizeof(KV)*n;
        case KVWIN: return sizeof(KV)*W;
        case LINEAR: return D*sizeof(double);
        case FUSED: case HCSN: return sizeof(Shared);
        case ADDRESS: return U*sizeof(int8_t);
        case SLOT: return U*sizeof(Cell);
        case SCAN: return n*sizeof(uint32_t);
        default: return 0;
    }
}
static void init(Kind k,void *mem,size_t size) {
    if(size) memset(mem,0,size);
    if(k==HCSN || k==FUSED) for(int j=0;j<D;++j) {
        Shared *s=mem;
        s->pos[j]=s->neg[j]=(Cell){.375,1.};
    }
}
int main(int argc,char **argv) {
    if(argc!=6) return 2;
    Kind k=(Kind)atoi(argv[1]);
    int n=atoi(argv[2]),repeats=atoi(argv[3]);
    if(k>SCAN || n<128 || n>16384 || repeats<1 || repeats>15) return 3;
    gain=strtod(argv[4],NULL);
    if(!(gain>0 && gain<1)) return 4;
    decay=1-gain; delta=-log(decay);
    anchor=.5*(advance((Cell){.375,1.},.6).b+advance((Cell){.375,1.},-.6).b);
    const int length=k< KVALL ? n:2*n;
    const size_t sz=bytes(k,n),work=(k==FIR ? n*sizeof(double):0);
    Token *t=malloc(sizeof(Token)*n);
    double *output=malloc(sizeof(double)*n);
    int *hit=malloc(sizeof(int)*n);
    double *table=work ? malloc(work):NULL;
    void *mem=sz ? malloc(sz):NULL;
    if(!t || !output || !hit || (sz && !mem) || (work && !table)) return 5;
    if(fread(t,sizeof(Token),n,stdin)!=(size_t)n) return 6;
    for(int i=0;i<n;++i) {
        if(!(fabs(t[i].x)<=1 && fabs(t[i].v)==1 && t[i].id>=0 && t[i].id<U
            && t[i].q>=0 && t[i].q<U)) return 7;
        output[i]=0.;
        hit[i]=1;
    }
    double setup=ns();
    if(k==FUSED) for(int z=0;z<2;++z) {
        double x=z ? .6:-.6;
        constants[z][0]=advance((Cell){0.,0.},x);
        constants[z][1]=advance((Cell){1.,0.},x);
        constants[z][2]=advance((Cell){0.,1.},x);
    }
    for(int i=0;k==FIR && i<n;++i) table[i]=gain*exp(-delta*i);
    setup=ns()-setup;
    printf("data %d %zu %zu %zu %.0f\n",length,sz,work,sizeof(Filter),setup);
    const int single=(k==FULL||k==FIR||k==KVALL||k==SCAN) ?
                    (n<1024 ? 2048:256):8192;
    for(int r=-1;r<repeats;++r) {
        double t0,t1,t2,t3,t4,prep=ns();
        init(k,mem,sz);
        Filter state={{.375,1.},0.},before=state;
        prep=ns()-prep;
        double sum=0.;
        if(k<KVALL) {
            t0=ns();
            for(int i=0;i<n-1;++i) output[i]=append(k,&state,i,t[i].x,mem,table);
            before=state;
            output[n-1]=append(k,&state,n-1,t[n-1].x,mem,table);
            t1=ns();t2=t1;
            t3=ns();
            for(int j=0;j<single;++j) {
                /* Repeat the last position; prior state and all used prefix slots fixed. */
                state=before;
                sum+=append(k,&state,n-1,t[n-1].x,mem,table);
            }
            t4=ns();
        } else {
            t0=ns();
            for(int i=0;i<n;++i) store_value(k,mem,i,(unsigned)t[i].id,t[i].v);
            t1=ns();
            for(int i=0;i<n;++i) output[i]=recall(k,mem,n,(unsigned)t[i].q,&hit[i]);
            t2=ns();
            int found=0;
            t3=ns();
            for(int j=0;j<single;++j) {
                sum+=recall(k,mem,n,(unsigned)t[j%n].q,&found);
            }
            t4=ns();
        }
        sink+=sum;
        if(r>=0) printf("ns %.0f %.0f %.0f %.0f %d\n",prep,t1-t0,t2-t1,t4-t3,single);
    }
    printf("peak %ld\n",peak_kib());
    FILE *f=fopen(argv[5],"wb");
    if(!f || fwrite(output,sizeof(double),n,f)!=(size_t)n ||
        fwrite(hit,sizeof(int),n,f)!=(size_t)n || fclose(f)) return 8;
    free(mem);free(table);free(output);free(t);free(hit);
    return !isfinite(sink);
}
