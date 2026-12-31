/* Exact-decision accelerator for gp_port. Trusted local model tables only.
   GNU C / x86-64, -O3 -std=c11 -ffp-contract=off -fno-fast-math -fPIC -shared -lm */
#include <stdint.h>
#include <math.h>
#include <float.h>
#include <fenv.h>
_Static_assert(FLT_RADIX==2 && DBL_MANT_DIG==53 && FLT_EVAL_METHOD==0, "binary64");
typedef __uint128_t U;
typedef uint64_t W;
static U C[97][97];
static W small[64][64];
int gp_init(void){
    C[0][0]=1;
    for(int n=1;n<=96;++n){
        C[n][0]=1;
        for(int k=1;k<=n;++k) C[n][k]=C[n-1][k]+C[n-1][k-1];
    }
    for(int i=0;i<64;++i)for(int j=0;j<=i;++j)small[i][j]=(W)C[i][j];
    return fegetround()==FE_TONEAREST;
}
static inline U unr(int n,int k,U r){
    W top=0,row=0;
    int i=n-1;
    for(;i>=64;--i){
        U cut=C[i][k];
        int bit=r>=cut;
        r-=cut&(-(U)bit);
        k-=bit;
        top=(top<<1)|bit;
    }
    /* Under the strict-majority contract k <= 47. */
    W z=(W)r;
    for(;i>=0;--i){
        W cut=small[i][k];
        int bit=z>=cut;
        z-=cut&(-(W)bit);
        k-=bit;
        row=(row<<1)|bit;
    }
    return ((U)top<<64)|row;
}
static inline U unrank(int n,int a,int b,int c,U r){
    if(b<0)return unr(n,a,r);
    U high=r/C[3][c],last=r-high*C[3][c];
    U front=high/C[n-6][b],mid=high-front*C[n-6][b];
    return unr(3,a,front)|(unr(n-6,b,mid)<<3)|(unr(3,c,last)<<(n-3));
}
/* h=0 branches depend only on total count. h=32 one-switch on tail count. */
static inline void mass(int n,int k,U x,const double *restrict mats,double *P,double *M){
    double p[8],m[8];
    unsigned last=(unsigned)(x>>(3*n/4));
    int q=k+n/4-2*__builtin_popcount(last);
    const double *fixed=mats+3*256*32;
    double a=fixed[2*k]+ldexp(1.,7*n+2*q);
    double b=fixed[2*k+1]+ldexp(1.,9*n-2*q);
    for(int i=0;i<8;i++) p[i]=m[i]=1.;
    for(int t=0;t<n;t+=8){
        int group=(t>=n/2)+(t==3*n/4);
        const double *A=mats+((group<<8)+(unsigned)(x&255))*32;
        for(int i=0;i<8;i++){
            double u=p[i],v=m[i];
            p[i]=A[i]*u+A[8+i]*v;
            m[i]=A[16+i]*u+A[24+i]*v;
        }
        x>>=8;
    }
    for(int i=0;i<8;i++){a+=p[i];b+=m[i];}
    *P=a;*M=b;
}
static inline void act(int n,U x,const double *restrict bank,double *out){
    double B[4]={.5,.5,.5,.5},A[4]={.5,.5,.5,.5},H[4]={.5,.5,.5,.5},z[4];
    double v[2]={0,0},w[2]={1,1};
    const double decay=bank[120],gain=bank[121],scale=bank[122];
    for(int t=0;t<=n;t++){
        int symbol=t==n?1:2-2*(int)(x&1);
        x>>=1;
        for(int j=0;j<2;j++){
            if(t<n){
                double p=.01+.98/(1.+exp(-4.*v[j]));
                w[j]*=symbol?p:(1.-p);
            }
            const double *q=bank+40*symbol+20*j;
            for(int h=0;h<2;h++){
                int i=2*j+h;
                B[i]=q[h]*B[i]+q[h+4]*A[i]+q[h+8];
                A[i]=q[h+12]*A[i]+q[h+16];
                H[i]=decay*H[i]+gain*B[i];
                z[i]=6.*(B[i]-.375)/2.*scale;
            }
            v[j]=2.*(z[2*j]-z[2*j+1]);
        }
    }
    out[0]=(w[0]*v[0]+w[1]*v[1])/(w[0]+w[1]);
    for(int j=0;j<2;j++)out[j+1]=2.*v[j]-2.*(H[2*j]-.5)+2.*(H[2*j+1]-.5);
}
static inline int fee(double *s,double guard){
    if(!isfinite(s[0])||!isfinite(s[1])||!isfinite(s[2])||fabs(s[0])<=guard)return -1;
    if(s[0]<0.)return 0;
    if(fabs(s[1])<=1.e-9||fabs(s[2])<=1.e-9)return -1;
    return s[1]>0.&&s[2]>0.?16:8;
}
/* rc=0 reject, 1 win, >=2 defer. Diagnostic buffers hold a complete column. */
int gp_eval(int n,int a,int b,int c,W lo,W hi,int pay,double T,double guard,
            const double *mats,const double *bank,int *cost,W *keys,double *values){
    if((n!=32&&n!=96)||(b<0?(a<0||a>n):(a<0||a>3||c<0||c>3||b>n-6))||
       fegetround()!=FE_TONEAREST||!isfinite(T)||T<=0.||!(guard>=1.e-8))return 9;
    int k=b<0?a:a+b+c;
    if(k*2>=n)return 9;
    U N=b<0?C[n][a]:C[3][a]*C[n-6][b]*C[3][c],R=((U)hi<<64)|lo;
    U D=N/512;
    if(!D||R>=N)return 9;
    U col=R%D;
    int l=(int)((N-1-col)/D)+1;
    if(l>1023||l<512)return 9;
    cost[0]=l;cost[1]=cost[2]=0;
    double z[3];
    if(!keys){
        cost[2]++;
        act(n,unrank(n,a,b,c,R),bank,z);
        if(fee(z,guard)!=pay)return 2;
    }
    for(int i=l-1;i>=0;i--){
        U rank=col+(U)i*D;
        if(rank==R&&!keys)continue;
        U x=unrank(n,a,b,c,rank);
        double p,m;
        mass(n,k,x,mats,&p,&m);
        ++cost[1];
        if(keys){
            keys[2*i]=(W)x;keys[2*i+1]=(W)(x>>64);
            values[5*i]=p;values[5*i+1]=m;
            act(n,x,bank,values+5*i+2);
            ++cost[2];continue;
        }
        if(!isfinite(p+m)||!(p>0.&&m>0.))return 3;
        const double diff=m-p, eps=1.e-8*(p+m), gap=1.e-9*(p+m+T);
        if(64.*diff-8.*p < -eps || diff < T-gap)continue;
        ++cost[2];
        act(n,x,bank,z);
        int f=fee(z,guard);
        if(f<0)return 4;
        if(!f)continue;
        double cash=64.*diff-f*p;
        if(cash < -eps)continue;
        if(cash<=eps || diff<=T+gap)return 5;
        return 0;
    }
    return 1;
}
