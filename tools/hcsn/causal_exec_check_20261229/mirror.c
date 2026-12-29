/* Independent scalar mirror of the arithmetic only. No Cell or Rust runtime. */
#include <stdint.h>
#include <stddef.h>
#include <math.h>
#include <float.h>

#define Q (INT64_C(1)<<24)
_Static_assert(sizeof(float)==4 && FLT_MANT_DIG==24 && FLT_RADIX==2, "binary32 required");
_Static_assert(sizeof(double)==8 && DBL_MANT_DIG==53, "binary64 required");

/* Iteration order and scalar binary32 rounding are intentional. Build without FMA. */
int mat(int n,int d,int k,const float *x,const float *w,const float *bias,float *out) {
    for(int t=0;t<n;t++)
        for(int i=0;i<k;i++){
            float sum=0;
            for(int j=0;j<d;j++) sum+=w[i*d+j]*x[t*d+j];
            out[t*k+i]=sum+(bias?bias[i]:0.0f);
            if(!isfinite(out[t*k+i])) return 1;
        }
    return 0;
}

static int law(float drive,float clock,int64_t *p) {
    double x=.825-(double)drive;
    double y=fmax(0.,x),z=exp(-y),gap=-expm1(-y);
    double call=gap*gap*((469./2474.)*(2.+z)+(2944./11133.)*(3.+2.*z+z*z))
               +(640./3711.)*(y*exp(-4.*y)-gap);
    double put=(1.+3.*y)*exp(-3.*y);
    double hit=x>=0.?(.625+.5*y)*z*z:1.-.375*exp(2.*x);
    double dt=.05+.95/(1.+exp(-fmax(-50.,fmin(50.,clock))));
    double rate=.5+hit, eq=.5/rate, db=exp(-.75*dt),da=exp(-rate*dt);
    double r=fabs(rate-.75)*dt;
    double g=.1875*hit*dt*fmax(db,da)*(r>0.?-expm1(-r)/r:1.);
    double target=(3.*fmax(0.,fmin(1.,call))+9.*put+4.*eq*hit)/16.;
    double coefs[]={db,g,(1.-db)*target-g*eq,da,(1.-da)*eq};
    for(int i=0;i<5;i++){
        if(!(coefs[i]>=0. && coefs[i]<=1.)) return 2;
        p[i]=(int64_t)floor(coefs[i]*Q);
    }
    if(p[0]+p[1]+p[2]>Q || p[3]+p[4]>Q || p[0]+p[1]>Q*122/125 || p[3]>Q*122/125)
        return 3;
    return 0;
}

int evolve(int n,int d,int reset,const int64_t *initial,
           const float *drive,const float *clock,const float *gate,
           int64_t *coefficients,int64_t *history,float *mix) {
    for(int t=0;t<n;t++)
        for(int i=0;i<d;i++){
            int j=t*d+i;
            int64_t *p=coefficients+j*5;
            int code=law(drive[j],clock[j],p);
            if(code) return code;
            int64_t *now=history+2*j;
            const int64_t *old=t==0||reset?initial:now-2*d;
            now[0]=(p[0]*old[0]+p[1]*old[1]+Q/2)/Q+p[2];
            now[1]=(p[3]*old[1]+Q/2)/Q+p[4];
            if(now[0]<0||now[0]>Q||now[1]<0||now[1]>Q) return 4;
            float b0=(float)initial[0]/(float)Q;
            float scale=1.0f+expf(-fminf(50.f,fmaxf(-50.f,gate[j])));
            mix[j]=((float)now[0]*(6.0f/(float)Q)-6.0f*b0)/scale;
        }
    return 0;
}
