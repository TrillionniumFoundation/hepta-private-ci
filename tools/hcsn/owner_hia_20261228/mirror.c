/* Arithmetic reference for the pinned model.rs. No service or owner code. */
#include <math.h>
#include <stddef.h>
#include <stdint.h>

#ifndef SYSTEM_EXPM1
/* Independent reduced-range F32 approximation of expm1.
 * Only for the bounded argument seen by this model. This has no effect on
 * weights, HIA, exposure, or the selection rule. */
static float reduced(float x) {
    if (!(x>=-2.f && x<=.3f)) return NAN;
    int n=(int)nearbyintf(x*1.4426950408889634f);
    float h=x-(float)n*0.69313812255859375f;
    float l=(float)n*9.05800061445916e-6f;
    float r=h-l, correction=(h-r)-l;
    /* A = 6/r (coth(r/2) - 2/r), expressed in r^2/2. */
    float t=r*(.5f*r);
    float a=1.f+t*(-1.f/30.f+t*(1.f/630.f+t*(-1.f/12600.f+t*
                           (1.f/249480.f-t*(691.f/3405402000.f)))));
    float b=3.f-a*(.5f*r);
    float f=t*((a-b)/(6.f-r*b));
    if (!n) return r-(r*f-t);
    float error=(r*(f-correction)-correction)-t;
    if (n==-1) return .5f*(r-error)-.5f;
    return ldexpf(1.f-(error-r),n)-1.f;
}
#define expm1f reduced
#endif

enum { D = 1024, T = 16, B = 11, N = T * B };

void affine(int width, const float *in, const float *w, const float *b, float *out) {
    for (int i=0;i<N;i++) {
        for (int j=0;j<D;j++) {
            double s=0.;
            for (int k=0;k<width;k++) {
                s+=(double)in[i*width+k]*(double)w[j*width+k];
            }
            out[i*D+j]=(float)s+b[j];
        }
    }
}

void rms(const float *in, float *out) {
    for (int i=0;i<N;i++) {
        double s=0.;
        for (int j=0;j<D;j++) {
            double x=in[i*D+j];
            s+=x*x;
        }
        float den=(float)sqrt(s/D+1.e-6);
        for (int j=0;j<D;j++) out[i*D+j]=in[i*D+j]/den;
    }
}

static float unit(float x) { return fminf(1.f,fmaxf(x,0.f)); }

int scan(const float *drive, const float *clock, const float *gate, float *out) {
    for (int i=0;i<B;i++) {
        for (int j=0;j<D;j++) {
            float b=.5f, u=.5f;
            for (int k=0;k<T;k++) {
                int p=(i*T+k)*D+j;
                float x=drive[p], y=fmaxf(.825f-x,0.f);
                float z=expf(-y), g=-expm1f(-y), zz=z*z;
                float call=unit(g*g*((469.f/2474.f)*(2.f+z)+(2944.f/11133.f)*(3.f+2.f*z+zz))
                                +(640.f/3711.f)*(y*(zz*zz)-g));
                float put=unit((1.f+3.f*y)*expf(-3.f*y));
                float hit=x<=.825f ? (.625f+.5f*y)*z*z : 1.f-.375f*expf(2.f*(.825f-x));
                float dt=.05f+.95f/(1.f+expf(-clock[p]));
                float rate=.5f+hit, steady=.5f/rate;
                float target=(3.f*call+9.f*put+4.f*steady*hit)/16.f;
                float db=expf(-.75f*dt), da=expf(-rate*dt);
                float v=(rate-.75f)*dt;
                float phi=fabsf(v)<1.e-4f ? 1.f+v*(-.5f+v*(1.f/6.f-v/24.f)) : -expm1f(-v)/v;
                float cross=.1875f*hit*dt*db*phi;
                float rb=-expm1f(-.75f*dt)*target-cross*steady;
                float ra=-expm1f(-rate*dt)*steady;
                b=db*b+cross*u+rb;
                u=da*u+ra;
                if (!(b>=0.f && b<=1.f && u>=0.f && u<=1.f)) return 1;
                out[p]=6.f*(b-.375f)/(1.f+expf(-gate[p]));
            }
        }
    }
    return 0;
}

void update(float *h,const float *out) {
    float scale=(float)(1./sqrt(24.));
    for (int i=0;i<N*D;i++) h[i]+=scale*out[i];
}
