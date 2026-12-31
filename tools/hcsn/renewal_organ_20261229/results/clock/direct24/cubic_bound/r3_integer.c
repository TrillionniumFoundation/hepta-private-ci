/* Positive raw moments rounded down. Uniform error padding. No floating point. */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
typedef uint64_t W;
typedef int64_t Z;
typedef __uint128_t U;
typedef __int128_t I;
#define Q ((W)1<<60)
#define D ((Z)1<<29)
typedef struct { W x[9][9]; } Moment;
typedef struct { W t[9][9]; } Mat;
typedef struct { Z a[9]; int nnz,id[9]; } Row;

static void transfer(Moment *target,const Moment *m,const Mat *T,W emission){
    W tmp[9][9];
    for(int i=0;i<9;i++)for(int j=0;j<9;j++){
        U v=0;
        for(int k=0;k<9;k++)v+=(U)T->t[i][k]*m->x[k][j];
        tmp[i][j]=v>>60;
    }
    for(int i=0;i<9;i++)for(int j=i;j<9;j++){
        U v=0;
        for(int k=0;k<9;k++)v+=(U)T->t[j][k]*tmp[i][k];
        W y=v>>60;
        target->x[i][j]+=((U)y*emission)>>60;
        if(j!=i)target->x[j][i]=target->x[i][j];
    }
}

static void back(Row *v,const Mat *M){
    Z x[9];
    for(int j=0;j<9;j++){
        I t=0;
        for(int i=0;i<9;i++)t+=(I)v->a[i]*M->t[i][j];
        x[j]=(Z)(t/(I)Q); /* C99 truncation to zero */
    }
    memcpy(v->a,x,sizeof(x));
}

static int set_indices(Row *v){
    v->nnz=0;
    Z sum=0;
    for(int i=0;i<9;i++){
        Z a=v->a[i];
        if(a)v->id[v->nnz++]=i;
        sum+=a<0?-a:a;
    }
    return sum<=9*D/2;
}


#define H ((Z)1<<36)
#define SCALE ((I)1<<79)
static Z mag(Z x){return x<0?-x:x;}
static void enclosure(const Row *v,Z e,Z *c,Z *r){
    const Z *a=v->a;
    *c=a[8]+((a[0]+a[2])*19+(a[1]+a[3])*45)/64;
    *r=(7*(mag(a[0])+mag(a[2]))+29*(mag(a[1]-a[0])+mag(a[3]-a[2]))+255)/256+1+e;
}
/* rows are F = f, J = f+r, L = -5*s/16-3*t/4 in Q36. */
static int cubic(const Row *r,Row *out,int k,Z *eta,int *cert){
    Z F,J,R,S,e=10*(k+1)+4;
    enclosure(r,e,&F,&R); enclosure(r+1,e,&J,&S);
    if(mag(F)>H/4||mag(J)>H/32||R>H/4||S>H/16)return 0;
    I linear=(I)H*H+(I)8192*J*J;
    I cross=(I)16384*F*J;
    for(int j=0;j<9;j++){
        out[0].a[j]=r[0].a[j]/(H/D);
        I z=linear*r[0].a[j]+cross*r[1].a[j]+(I)H*H*r[2].a[j];
        if(j==8)z-=cross*J;
        out[1].a[j]=(Z)(z/SCALE);
    }
    I residual=(I)8192*(2*(I)mag(J)*R*S+(I)(mag(F)+R)*S*S);
    I eval=(linear+(cross<0?-cross:cross)+(I)H*H)*e;
    eta[0]=9+(e+(H/D)-1)/(H/D)+128;
    eta[1]=9+(Z)((residual+eval+SCALE-1)/SCALE)+128;
    *cert=mag(F)>R+128*(H/D)?(F>0?1:-1):0;
    return eta[1]<D/2 && set_indices(out) && set_indices(out+1);
}

static void one(const Moment *m,const Row *r,W E,Z eta,W *p,W *q){
    I A=0,B=0;
    for(int t=0;t<r->nnz;t++){
        int i=r->id[t];
        I a=r->a[i];
        A+=a*m->x[i][8];
        I tmp=a*m->x[i][i];
        for(int j=0;j<t;j++){
            int d=r->id[j];
            tmp+=2*(I)r->a[d]*m->x[i][d];
        }
        B+=a*tmp;
    }
    W mass=m->x[8][8];
    *p=*q=0;
    I absA=A<0?-A:A;
    I center=absA-(I)eta*mass;
    if(center<=((I)5*E)*D)return;
    /* Cauchy lower bound. One of +/- may be positive. */
    U a=(U)center/D-5*E;
    I C=B-2*(I)eta*absA+(I)eta*eta*mass+((I)25*E)*D*D;
    if(C<=0)return;
    U b=((U)C+(U)D*D-1)>>58;
    W w=(W)((a*a)/b);
    if(A>0)*p=w;else*q=w;
}

int r3_integer(int n,int k,const int32_t *delta,const W *haz,const W *obs,
               const Mat *T,W *out){
    if(n-k<16||k<12||k>20||n>128)return 0;
    int cut=n-k,B=1;
    for(int i=0;i<n;i++)if(haz[i]>Q)return 0;
    if(obs[0]+obs[1]>Q)return 0;
    for(int i=0;i<cut;i++){
        if(delta[i]<-4096||delta[i]>4096)return 0;
        B+=abs(delta[i]);
    }
    if(B>4096)return 0;
    for(int s=0;s<3;s++)for(int i=0;i<9;i++){
        U sum=0;int count=0;
        for(int j=0;j<9;j++){
            sum+=T[s].t[i][j];
            count+=T[s].t[i][j]!=0;
        }
        if(count>3||sum>Q)return 0;
    }
    Moment *u=calloc(2*B,sizeof(Moment)),*v=calloc(2*B,sizeof(Moment));
    if(!u||!v){free(u);free(v);return 0;}
    int status=0;
    for(int z=0;z<2;z++)for(int i=0;i<9;i++)for(int j=0;j<9;j++)
        u[z*B].x[i][j]=Q>>(1+(i<8)+(j<8));
    int l=1;
    for(int t=0;t<cut;t++){
        memset(v,0,2*B*sizeof(Moment));
        for(int z=0;z<2;z++)for(int i=0;i<l;i++){
            Moment a;
            W h=haz[t];
            for(int r=0;r<9;r++)for(int j=0;j<9;j++){
                U w=(U)h*u[(1-z)*B+i].x[r][j]+(U)(Q-h)*u[z*B+i].x[r][j];
                a.x[r][j]=w>>60;
            }
            for(int s=0;s<2;s++){
                int shift=(s?1:-1)*delta[t];
                transfer(&v[z*B+i+(shift>0?shift:0)],&a,T+s,obs[s!=z]);
            }
        }
        Moment *p=v;v=u;u=p;
        l+=abs(delta[t]);
    }
    const W E=16*cut;

    int top=1<<k;
    U result[8]={0};
    for(int mask=0;mask<top;mask++){
        W w[2]={0,Q};
        Row in[3]={{{H,0,-H,0,0,0,0,0,0},0,{0}},
                  {{H,H,-H,-H,0,0,0,0,0},0,{0}},
                  {{0,0,0,0,-5*H/16,-3*H/4,5*H/16,3*H/4,0},0,{0}}};
        Row rows[2];Z eta[2];int cert;
        for(int j=0;j<3;j++)back(in+j,T+2);
        for(int t=n-1;t>=cut;t--){
            int s=(mask>>(t-cut))&1;
            W a=((U)w[0]*obs[s])>>60,b=((U)w[1]*obs[1-s])>>60,h=haz[t];
            w[0]=((U)(Q-h)*a+(U)h*b)>>60;
            w[1]=((U)(Q-h)*b+(U)h*a)>>60;
            for(int j=0;j<3;j++)back(in+j,T+s);
        }
        if(!cubic(in,rows,k,eta,&cert))goto done;
        for(int z=0;z<2;z++){
            if(!w[z])continue;
            for(int j=0;j<B;j++){
                Moment *m=&u[z*B+j];
                if(!m->x[8][8])continue;
                W a,b,c,d,M=m->x[8][8]+E;
                if(cert){a=cert>0?m->x[8][8]:0;b=cert<0?m->x[8][8]:0;}
                else one(m,rows,E,eta[0],&a,&b);
                one(m,rows+1,E,eta[1],&c,&d);
                if(a+b>M||c+d>M)goto done;
                W S[8]={a,b,c,d,a+d>M?a+d-M:0,b>c?b:c,b+c>M?b+c-M:0,a>d?a:d};
                for(int r=0;r<8;r++)result[r]+=(U)S[r]*w[z];
            }
        }
    }
    for(int r=0;r<8;r++){
        if(result[r]>(U)Q*Q/2)goto done;
        out[r]=(W)(result[r]>>59);
    }
    status=B;
done:
    free(v);free(u);return status;
}
