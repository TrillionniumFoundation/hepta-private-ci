// Analytic fusion of m,h packet generation with the three-cohort receiver.
// x,dx are B x T x W. y,dy are B x T x (2W). tape is B x T x (3W).
#include <cmath>
#ifdef __CUDACC__
#include <cuda_runtime.h>
#define DEVICE __device__ __forceinline__
#else
#define DEVICE inline
#endif

constexpr float tau=6.2831853071795864769f;
constexpr float resp=.85f/(3*3.14159265358979323846f);
constexpr int W=48;

DEVICE float drive(float x,const float *tab,float &slope) {
    float q=(.121f-.086f*x)*200;
    slope=0;
    if (q<=0) return 1;
    if (q>=60) return 0;
    int k=(int)q;
    q-=k;
    const float *p=tab+8*k;
    float a=p[4]-p[0], b=p[5]-p[1], c=p[6]-p[2], d=p[7]-p[3];
    float pos=fmaxf(0.f,a+q*(b+q*(c+q*d)));
    slope=-34.4f*pos*(b+q*(2*c+3*d*q));
    return pos*pos;
}

DEVICE void lane_forward(int n,int tmax,const float *x,const float *tab,float *y,float *tape) {
    int i=n%W,b=n/W;
    float p=0,v1=0,v2=0;
    for(int t=0;t<tmax;t++) {
        int base=(b*tmax+t)*W;
        float slope=0;
        float v=drive(x[base+i],tab,slope);
        float d=tau*v,a=tau*v1,h=tau*(v1+v2);
        float delta=resp*(sinf(d)+sinf(a+d)-sinf(a)+sinf(h+d)-sinf(h));
        y[2*base+i]=2*v-1;
        y[2*base+W+i]=2*v*p+delta;
        tape[3*base+i]=v;
        tape[3*base+W+i]=p;
        tape[3*base+2*W+i]=slope;
        p=.5f*p+v-.5f;
        v2=v1;
        v1=v;
    }
}

DEVICE void lane_backward(int n,int tmax,const float *dy,const float *tape,float *dx) {
    int i=n%W,b=n/W;
    float future=0,next1=0,next2=0;
    for(int t=tmax-1;t>=0;t--) {
        int base=(b*tmax+t)*W, k=3*base+i;
        float v=tape[k],p=tape[k+W],slope=tape[k+2*W];
        float v1=t>=1?tape[k-3*W]:0.f,v2=t>=2?tape[k-6*W]:0.f;
        float d=tau*v,a=tau*v1,h=tau*(v1+v2);
        float u=cosf(d), r=cosf(d+a), s=cosf(d+h);
        float g=dy[2*base+W+i], factor=g*resp*tau;
        float local=2*(dy[2*base+i]+p*g)+factor*(u+r+s);
        dx[base+i]=slope*(local+future+next1);
        float h2=factor*(s-cosf(h));
        next1=next2+factor*(r-cosf(a))+h2;
        next2=h2;
        future=.5f*future+2*v*g;
    }
}

#ifdef __CUDACC__
__global__ void forward(int n,int t,const float*x,const float*tab,float*y,float*tape) {
    int lane=blockIdx.x*blockDim.x+threadIdx.x;
    if(lane<n) lane_forward(lane,t,x,tab,y,tape);
}
__global__ void backward(int n,int t,const float*g,const float*tape,float*dx) {
    int lane=blockIdx.x*blockDim.x+threadIdx.x;
    if(lane<n) lane_backward(lane,t,g,tape,dx);
}

#define SAFE(x) do { cudaError_t e=(x); if(e!=cudaSuccess) return int(e); } while(0)
struct Buffer {
    float *p=nullptr;
    ~Buffer(){ if(p) cudaFree(p); }
    cudaError_t reserve(size_t n){return cudaMalloc(&p,n);}
};
struct Event {
    cudaEvent_t h=nullptr;
    ~Event(){ if(h) cudaEventDestroy(h); }
};

extern "C" int compute(int b,int t,const float*x,const float*tab,const float*g,
                        float*y,float*dx,int repeat,float*times) {
    if(b<1||b>128||t<1||t>1024||repeat<1||repeat>100) return -2;
    const size_t n=size_t(b)*t*W*sizeof(float);
    const size_t table=60*8*sizeof(float);
    Buffer u,coef,grad,out,act,res;
    SAFE(u.reserve(n)); SAFE(coef.reserve(table)); SAFE(grad.reserve(n*2));
    SAFE(out.reserve(n*2)); SAFE(act.reserve(n*3)); SAFE(res.reserve(n));
    SAFE(cudaMemcpy(u.p,x,n,cudaMemcpyHostToDevice));
    SAFE(cudaMemcpy(coef.p,tab,table,cudaMemcpyHostToDevice));
    SAFE(cudaMemcpy(grad.p,g,n*2,cudaMemcpyHostToDevice));
    const int threads=128, count=b*W, blocks=(count+threads-1)/threads;
    Event first,mid,last;
    SAFE(cudaEventCreate(&first.h)); SAFE(cudaEventCreate(&mid.h)); SAFE(cudaEventCreate(&last.h));
    for(int j=-1;j<7;j++) {
        SAFE(cudaEventRecord(first.h));
        for(int i=0;i<repeat;i++) forward<<<blocks,threads>>>(count,t,u.p,coef.p,out.p,act.p);
        SAFE(cudaGetLastError());
        SAFE(cudaEventRecord(mid.h));
        for(int i=0;i<repeat;i++) backward<<<blocks,threads>>>(count,t,grad.p,act.p,res.p);
        SAFE(cudaGetLastError());
        SAFE(cudaEventRecord(last.h)); SAFE(cudaEventSynchronize(last.h));
        if(j>=0) {
            SAFE(cudaEventElapsedTime(times+2*j,first.h,mid.h));
            SAFE(cudaEventElapsedTime(times+2*j+1,mid.h,last.h));
        }
    }
    SAFE(cudaMemcpy(y,out.p,2*n,cudaMemcpyDeviceToHost));
    SAFE(cudaMemcpy(dx,res.p,n,cudaMemcpyDeviceToHost));
    return 0;
}

extern "C" int gpu(char* name,int* ver) {
    cudaDeviceProp p;
    int d;
    SAFE(cudaGetDevice(&d));
    SAFE(cudaGetDeviceProperties(&p,d));
    for(int j=0;j<256;j++) name[j]=p.name[j];
    SAFE(cudaRuntimeGetVersion(ver));
    return p.major*10+p.minor;
}
#else
#include <vector>
extern "C" int compute(int b,int t,const float*x,const float*tab,const float*g,
                        float*y,float*dx,int repeat,float*times) {
    std::vector<float> tape(3*b*t*W);
    for(int n=0;n<b*W;n++) lane_forward(n,t,x,tab,y,tape.data());
    for(int n=0;n<b*W;n++) lane_backward(n,t,g,tape.data(),dx);
    return 0;
}
#endif
