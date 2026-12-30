/* Additional exact-history and packed attention controls. */
#define main previous_main
#include "stream.c"
#undef main

typedef struct {Cell s;double tail;} Prefix;
static double factor[D+1];

static NOINLINE double local_step(int mode, Prefix *p, double *values, int i,double x) {
    p->s=advance(p->s,x);
    if(mode==1 && i>=W)
        p->tail=decay*p->tail+gain*values[i%W];
    values[i%W]=p->s.b;
    int m=i+1>W ? W:i+1;
    double tmp=exp(-delta*m);
    /* 0 preserves only the original null token; 1 compresses the entire tail. */
    double num=mode==1 ? tmp*p->tail:0.;
    double den=mode==1 ? tmp:exp(-delta*(i+1));
    for(int j=0;j<m;++j) {
        double mass=gain*exp(-delta*j);
        num+=mass*values[(i-j)%W];
        den+=mass;
    }
    return num/den;
}

static NOINLINE double packed_read(const uint32_t *p,int n,unsigned id,int *hit) {
    double num=0.,den=0.;
    *hit=0;
    for(int i=0;i<n;++i) {
        int h=__builtin_popcount((p[i]>>1)^id);
        *hit |= h==0;
        num += (p[i]&1) ? factor[h] : -factor[h];
        den += factor[h];
    }
    return num/den;
}

static NOINLINE double baseline(unsigned id) {
    return (double)(id&1U);
}

int main(int argc,char **argv) {
    if(argc!=6) return 2;
    int mode=atoi(argv[1]),n=atoi(argv[2]),reps=atoi(argv[3]);
    if(mode<0||mode>3||n<128||n>16384||reps<1||reps>15) return 3;
    gain=strtod(argv[4],NULL);
    if(!(gain>0 && gain<1)) return 4;
    decay=1-gain; delta=-log(decay);
    int m=mode==2 ? n:160;
    int size=mode<2 ? (int)(W*sizeof(double)):m*(int)sizeof(uint32_t);
    Token *t=malloc(sizeof(Token)*n);
    void *mem=malloc(size);
    int *hit=malloc(sizeof(int)*n);
    double *output=malloc(sizeof(double)*n);
    if(!t||!output||!hit||!mem) return 5;
    if(fread(t,sizeof(Token),n,stdin)!=(size_t)n) return 6;
    for(int i=0;i<n;++i) {
        if(!(fabs(t[i].x)<=1 && fabs(t[i].v)==1 && t[i].id>=0 && t[i].id<U
            && t[i].q>=0 && t[i].q<U)) return 7;
        output[i]=0.;
        hit[i]=1;
    }
    double setup=ns();
    if(mode>=2) for(int j=0;j<=D;++j) factor[j]=exp(-16.*j);
    setup=ns()-setup;
    printf("data %d %d %zu %zu %.0f\n",mode<2?n:2*n,size,
           mode<2 ? (size_t)0:sizeof(factor),sizeof(Prefix),setup);
    const int single=mode==2 ? (n<1024?2048:256):8192;
    for(int r=-1;r<reps;++r) {
        double prep=ns();
        memset(mem,0,size);
        Prefix current={{.375,1.},0.},saved=current;
        prep=ns()-prep;
        double sum=0.,t0,t1,t2,t3,t4;
        if(mode<2) {
            t0=ns();
            for(int i=0;i<n-1;++i)
                output[i]=local_step(mode,&current,mem,i,t[i].x);
            saved=current;
            double prior=((double*)mem)[(n-1)%W];
            output[n-1]=local_step(mode,&current,mem,n-1,t[n-1].x);
            t1=ns();t2=t1;
            t3=ns();
            for(int i=0;i<single;++i) {
                current=saved;
                ((double*)mem)[(n-1)%W]=prior;
                sum+=local_step(mode,&current,mem,n-1,t[n-1].x);
            }
            t4=ns();
        } else {
            uint32_t *p=mem;
            int len=m<n ? m:n;
            t0=ns();
            for(int i=0;i<n;++i) p[i%m]=((unsigned)t[i].id<<1)|(t[i].v>0);
            t1=ns();
            for(int i=0;i<n;++i) output[i]=packed_read(p,len,(unsigned)t[i].q,&hit[i]);
            t2=ns();
            int seen=0;
            t3=ns();
            for(int i=0;i<single;++i) sum+=packed_read(p,len,(unsigned)t[i%n].q,&seen);
            t4=ns();
        }
        sink+=sum;
        if(r>=0) printf("ns %.0f %.0f %.0f %.0f %d\n",prep,t1-t0,t2-t1,t4-t3,single);
    }
    double t0=ns(),sum=0.;
    for(int i=0;i<8192;++i) sum+=baseline((unsigned)t[i%n].q);
    sink+=sum;
    printf("base %.0f\n",ns()-t0);
    printf("peak %ld\n",peak_kib());
    FILE *f=fopen(argv[5],"wb");
    if(!f || fwrite(output,sizeof(double),n,f)!=(size_t)n ||
        fwrite(hit,sizeof(int),n,f)!=(size_t)n || fclose(f)) return 8;
    free(mem);free(output);free(hit);free(t);
    return !isfinite(sink);
}
