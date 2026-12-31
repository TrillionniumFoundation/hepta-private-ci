/* Independent binary-level enumeration. Keep one initial bit fixed by global opposition. */
#include <stdint.h>
#include <stdio.h>
#include <assert.h>
#include <inttypes.h>
typedef uint64_t U;
typedef __uint128_t B;
typedef struct { U z,s,f; } Lane;
static U c[2][3][7],n[22],m[22];
static U rnd(B x,int k){
    U q=x>>k,t=(x-((B)q<<k));
    return q+((t*2+(q&1))>(UINT64_C(1)<<k));
}
static Lane step(Lane x,U *a,int p){
    Lane y;
    B f=(B)a[0]*x.f+((B)a[1]<<p);
    B z=(B)a[2]*x.z+(B)a[3]*x.s+((B)a[4]<<p);
    B s=(B)a[5]*x.s+((B)a[6]<<p);
    if(p==32)assert(f<=UINT64_MAX&&s<=UINT64_MAX&&z<=UINT64_MAX);
    y.f=rnd(f,p);y.z=rnd(z,p);y.s=rnd(s,p);
    return y;
}
static U mag(Lane left,Lane right){
    U a=8*left.f+6*left.s+3*left.z,b=8*right.f+6*right.s+3*right.z;
    return a<b?b-a:a-b;
}
static void visit(int lag,int bits,int t,Lane *l,U code){
    if(t==21)return;
    for(int u=0;u<2;u++){
        int symbol=u-(bits&1);
        Lane z[4];
        for(int k=0;k<4;k++)z[k]=step(l[k],c[k/2][(k&1)?1-symbol:1+symbol],k<2?32:49);
        U v=mag(z[0],z[1]),w=mag(z[2],z[3]);
        U a=rnd(v,21),b=rnd(w,38);
        assert(a<16384 && b<16384);
        int distance=(int)(v&2097151)-1048576;
        U key=3*code+1+symbol;
        if(a!=b){
            m[t+1]++;
            assert(distance>=-26 && distance<=17);
        }
        n[t+1]++;
        if(distance>=-26&&distance<=17)
            printf("R %d %" PRIu64 " %" PRIu64 " %" PRIu64 " %" PRIu64 "\n",lag,key,v,a,b);
        visit(lag,(bits>>1)|(u<<(lag-1)),t+1,z,key);
    }
}
int main(void){
    for(int j=0;j<2;j++)for(int v=0;v<3;v++)for(int i=0;i<7;i++)assert(scanf("%" SCNu64,&c[j][v][i])==1);
    Lane root[4];
    for(int k=0;k<4;k++){
        U v=UINT64_C(1)<<(k<2?31:48);
        root[k]=(Lane){v,v,v};
    }
    for(int lag=1;lag<=2;lag++){
        for(int j=0;j<22;j++)n[j]=m[j]=0;
        for(int bit=0;bit<lag;bit++)visit(lag,2*bit,0,root,1);
        for(int j=1;j<22;j++)printf("S %d %d %" PRIu64 " %" PRIu64 "\n",lag,j,n[j],m[j]);
    }
}
