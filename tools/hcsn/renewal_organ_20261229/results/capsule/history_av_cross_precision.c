/* Integer-only crossing-domain coverage. Both lag channels, up to sign. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <inttypes.h>
#include <assert.h>
typedef uint64_t U;
typedef __uint128_t B;
typedef struct { U f[2],s[2],z[2]; } State;
static U bank[50][3][7],count[3][22],bad[3][50][22],first[3][50];
static int earliest[3][50];
static U roundp(B a,int p) {
    U q=a>>p, r=(U)a&(((U)1<<p)-1), h=(U)1<<(p-1);
    return q+(r>h||(r==h&&(q&1)));
}
static State advance(State x,int p,int v) {
    State out;
    for (int i=0;i<2;i++) {
        U *c=bank[p][1+(i?-v:v)];
        out.f[i]=roundp((B)c[0]*x.f[i]+((B)c[1]<<p),p);
        out.s[i]=roundp((B)c[5]*x.s[i]+((B)c[6]<<p),p);
        out.z[i]=roundp((B)c[2]*x.z[i]+(B)c[3]*x.s[i]+((B)c[4]<<p),p);
    }
    return out;
}
static int score(State x,int p) {
    int64_t a=(x.f[1]+0LL)*8+x.s[1]*6+x.z[1]*3;
    int64_t b=(x.f[0]+0LL)*8+x.s[0]*6+x.z[0]*3;
    U y=(a>b)?a-b:b-a;
    U z=p>11?roundp(y,p-11):y<<(11-p);
    int w=z>16384?16384:(int)z;
    return (a>b)?w:-w;
}
static State init(int p){
    U a=((U)1)<<(p-1);
    State s={{a,a},{a,a},{a,a}};
    return s;
}
static void dfs(int lag,int n,U key,int even,int odd,State truth,State *other) {
    if (n==21)return;
    int side=n%lag;
    int prev=side?odd:even;
    for (int v=-1;v<=1;v++) {
        if (v && (prev==v||(v>0&&!even&&!odd)))continue;
        U next=3*key+1+v;
        State exact=advance(truth,49,v);
        int q=score(exact,49);
        State trial[50];
        int nonzero=(even||odd||v);
        if (nonzero)count[lag][n+1]++;
        for(int p=1;p<=48;p++) {
            trial[p]=advance(other[p],p,v);
            int z=score(trial[p],p);
            if(z!=q) {
                bad[lag][p][n+1]++;
                if(earliest[lag][p]==0||earliest[lag][p]>n+1) {
                    earliest[lag][p]=n+1;
                    first[lag][p]=next;
                }
            }
        }
        int sign=v?v:prev;
        dfs(lag,n+1,next,side?even:sign,side?sign:odd,exact,trial);
    }
}

int main(void){
    for(int p=1;p<=49;p++) for(int v=0;v<3;v++) for(int i=0;i<7;i++)
        assert(scanf("%" SCNu64,&bank[p][v][i])==1);
    for(int lag=1;lag<=2;lag++){
        State root[50];
        for(int p=1;p<=48;p++)root[p]=init(p);
        dfs(lag,0,1,0,0,init(49),root);
        for(int n=1;n<=21;n++)printf("C %d %d %" PRIu64 "\n",lag,n,count[lag][n]);
        for(int p=1;p<=48;p++){
            printf("P %d %d %" PRIu64,lag,p,first[lag][p]);
            for(int n=1;n<=21;n++)printf(" %" PRIu64,bad[lag][p][n]);
            puts("");
        }
    }
}
