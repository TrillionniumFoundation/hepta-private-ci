// Independent, layer-major implementation of the fixed CPU readout trajectory.
// Load a single row-major affine once for all 16 inputs. No fast math or contraction.
#include <math.h>

void linear(int d, int k, const float *x, const float *w, const float *bias, float *dest) {
    for(int i=0; i<d; i++) {
        double acc[16]={0};
        for(int j=0; j<k; j++) {
            const double coef=w[i*k+j];
            for(int t=0; t<16; t++)
                acc[t]+=coef*(double)x[t*k+j];
        }
        for(int t=0; t<16; t++)
            dest[t*d+i]=(float)acc[t]+bias[i];
    }
}

void normal(int d, const float *x, float *y) {
    for(int t=0; t<16; t++) {
        double ss=0;
        for(int j=t*d; j<(t+1)*d; j++)
            ss+=(double)x[j]*(double)x[j];
        float norm=(float)sqrt(ss/d+0.000001);
        for(int j=t*d; j<(t+1)*d; j++)
            y[j]=x[j]/norm;
    }
}

void residual(int d, int n, float *x, const float *value) {
    const float a=(float)(1.0/sqrt((double)n));
    for(int j=0;j<16*d;j++) x[j]+=a*value[j];
}

static float saturate(float x) {
    return x<0?0.0f:(x>1?1.0f:x);
}

void path(int d, const float *x, const float *clk, const float *gate, float *states, float *out) {
    for(int i=0; i<d; i++) {
        float b=0.5f, u=0.5f;
        for(int t=0; t<16; t++) {
            int j=t*d+i;
            float y=x[j]<0.825f?0.825f-x[j]:0.f;
            float z=expf(-y), g=-expm1f(-y), sq=z*z;
            float p=g*g*((469.f/2474.f)*(2.f+z)+(2944.f/11133.f)*(3.f+2.f*z+sq));
            float c=saturate(p+(640.f/3711.f)*(y*(sq*sq)-g));
            float put=saturate((1.f+3.f*y)*expf(-3.f*y));
            float hit=x[j]>0.825f?1.f-0.375f*expf(2.f*(0.825f-x[j])):(0.625f+0.5f*y)*z*z;
            float dt=0.05f+0.95f/(1.f+expf(-clk[j]));
            float r=0.5f+hit, steady=0.5f/r;
            float target=(3.f*c+9.f*put+4.f*steady*hit)/16.f;
            float db=expf(-0.75f*dt), du=expf(-r*dt);
            float v=(r-0.75f)*dt;
            float phi=v>-0.0001f && v<0.0001f ? 1.f+v*(-0.5f+v*(1.f/6.f-v/24.f)) : -expm1f(-v)/v;
            float factor=0.1875f*hit*dt*db*phi;
            float a=-expm1f(-0.75f*dt)*target-factor*steady;
            float m=-expm1f(-r*dt)*steady;
            b=(db*b+factor*u)+a;
            u=du*u+m;
            states[(2*t)*d+i]=b;
            states[(2*t+1)*d+i]=u;
            out[j]=6.f*(b-0.375f)/(1.f+expf(-gate[j]));
        }
    }
}
