/* Different orientation, tree order, fixed edge guard and word coding from the C++ proof. */
#include <stdio.h>
#include <stdint.h>
#include <math.h>
#include <fenv.h>
#include <float.h>
#include <stdlib.h>

static double table[3][2][5][2];
typedef struct {double af[2],as[2],bs[2];} State;
typedef uint64_t U;
static U counts[21],edges[21];
static FILE *out;

static inline State step(State p,int i) {
    State n;
    for(int l=0;l<2;l++){
        n.af[l]=table[i][0][4][l]+p.af[l]*table[i][0][3][l];
        n.as[l]=table[i][1][4][l]+p.as[l]*table[i][1][3][l];
        // Alternative association of positive terms.
        n.bs[l]=(table[i][1][2][l]+p.as[l]*table[i][1][1][l])+p.bs[l]*table[i][1][0][l];
    }
    return n;
}
static void visit(State p,int t,U code,int chosen){
    for(int digit=0;digit<=(chosen?2:1);digit++){
        // ternary 0 is neutral, 1 is negative and 2 is positive.
        const int i=digit?digit-1+(digit==2):1;
        const State n=step(p,i);
        const U next=code|((U)digit<<(2*t));
        if(next){
            counts[t]++;
            double r=(n.af[1]-n.af[0])*4.;
            double s=(n.bs[1]-n.bs[0])*1.5;
            double w=(n.as[1]-n.as[0])*3.;
            const double x=((w+s)+r)*4096.;
            const double fractional=x-floor(x);
            if(fabs(fractional-.5)<=0x1p-21){
                edges[t]++;
                U packed=next|((U)(t+1)<<48);
                if(fwrite(&packed,sizeof(packed),1,out)!=1)abort();
            }
        }
        if(t<20)visit(n,t+1,next,chosen||digit);
    }
}
int main(void){
    if(sizeof(double)!=8 || DBL_MANT_DIG!=53 || fesetround(FE_TONEAREST))return 2;
    FILE* f=fopen("bank.bin","rb");
    if(!f || fread(table,sizeof(table),1,f)!=1 || fclose(f))return 3;
    out=fopen("edge.bin","wbx");
    if(!out)return 4;
    State z={{.5,.5},{.5,.5},{.5,.5}};
    visit(z,0,0,0);
    if(fclose(out))return 5;
    U p=1;
    for(int t=0;t<21;t++){
        p*=3;
        if(counts[t]!=(p-1)/2)return 6;
        printf("%llu %llu\n",(unsigned long long)counts[t],(unsigned long long)edges[t]);
    }
    return 0;
}
