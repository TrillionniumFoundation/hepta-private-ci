// Specialization of the paired HAR model. One warp per example, one lane per pair.
// nvcc -O3 -std=c++17 -arch=sm_89 paired.cu -o paired
#include <cuda_runtime.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <vector>

constexpr int TRAIN = 512, TEST = 2947, PARAM = 1782, FEATURES = 96;
constexpr int B1 = 288, W2 = 312, B2 = 1464, WO = 1488, BO = 1776;
constexpr float tau = 6.283185307179586f, rho = .85f;
#define GPU(expr) do { cudaError_t res = (expr); if (res != cudaSuccess) { \
  fprintf(stderr, "line %d: %s\n", __LINE__, cudaGetErrorString(res)); exit(2); } } while (0)

__device__ float fire(float u, const float *table, float &slope) {
    float q = (0.121f - 0.086f*u)*200.f;
    if (q <= 0 || q >= 60) {
        slope = 0;
        return q <= 0 ? 1.f : 0.f;
    }
    int i = int(q);
    float f = q-i;
    const float *p = table+8*i;
    float a = p[4]-p[0], b = p[5]-p[1], c = p[6]-p[2], d = p[7]-p[3];
    float v = fmaxf(0.f, a + f*(b+f*(c+f*d)));
    slope = -34.4f*v*(b+f*(2*c+3*d*f));
    return v*v;
}

template<bool backward>
__global__ void paired(const float *x, const float *label, const float *w,
                       float *out, float *ce, float *dx, float *partial) {
    int n = blockIdx.x, j = threadIdx.x;
    x += n*FEATURES;
    __shared__ float h[2][8][48], du[2][8][24], logits[6], dl[6];
    float slope[2][8], phi[2][8];
    for (int l=0; l<2; ++l) {
        if (j<24) {
            int dim = l ? 48 : 12;
            const float *weight = w + (l ? W2 : 0) + dim*j;
            float base=0, contrast=0, phase=0, last=0;
            for (int i=0; i<8; ++i) {
                const float *in = l ? h[0][i] : x+12*i;
                float u = w[(l ? B2 : B1)+j];
                for (int k=0; k<dim; ++k) u += in[k]*weight[k];
                float v = fire(u,w+PARAM,slope[l][i]);
                phase += v;
                phi[l][i] = phase;
                float sine = sinf(tau*phase);
                contrast = .5f*contrast + (rho/tau)*(sine-last);
                base = .5f*base + v - .5f;
                last = sine;
                h[l][i][j] = base + contrast;
                h[l][i][24+j] = base - contrast;
            }
        }
        __syncthreads();
    }
    if (j<6) {
        float p=w[BO+j];
        for (int k=0;k<48;++k) {
            float pooled=0;
            for (int i=0;i<8;++i) pooled += h[1][i][k];
            p += .125f*w[WO+48*j+k]*pooled;
        }
        logits[j]=out[n*6+j]=p;
    }
    if (!backward) return;
    __syncthreads();
    if (j==0) {
        float a=logits[0], total=0;
        for (int k=1;k<6;++k) a=fmaxf(a,logits[k]);
        for (int k=0;k<6;++k) total+=expf(logits[k]-a);
        int cls=int(label[n]);
        ce[n]=logf(total)+a-logits[cls];
        for (int k=0;k<6;++k) dl[k]=expf(logits[k]-a)/total - float(cls==k);
    }
    __syncthreads();
    for (int l=1;l>=0;--l) {
        if (j<24) {
            float plus=0,minus=0,future=0,next_diff=0;
            for (int i=7;i>=0;--i) {
                plus*=.5f;
                minus*=.5f;
                for(int k=0;k<(l ? 6 : 24);++k) {
                    float g=l ? dl[k]*.125f : du[1][i][k];
                    int ix=(l ? WO : W2)+k*48+j;
                    plus += w[ix]*g;
                    minus += w[ix+24]*g;
                }
                float diff=plus-minus;
                future += rho*cosf(tau*phi[l][i])*(diff-next_diff);
                du[l][i][j]=slope[l][i]*(plus+minus+future);
                next_diff=diff;
            }
        }
        __syncthreads();
    }
    for(int c=j;c<FEATURES;c+=32) {
        float g=0;
        for (int k=0;k<24;++k) g+=du[0][c/12][k]*w[k*12+c%12];
        dx[n*FEATURES+c]=g;
    }
    for(int c=j;c<PARAM;c+=32) {
        float g=0;
        if(c<B1) for(int i=0;i<8;++i) g+=du[0][i][c/12]*x[12*i+c%12];
        else if(c<W2) for(int i=0;i<8;++i) g+=du[0][i][c-B1];
        else if(c<B2) for(int i=0;i<8;++i) g+=du[1][i][(c-W2)/48]*h[0][i][(c-W2)%48];
        else if(c<WO) for(int i=0;i<8;++i) g+=du[1][i][c-B2];
        else if(c<BO) for(int i=0;i<8;++i) g+=.125f*dl[(c-WO)/48]*h[1][i][(c-WO)%48];
        else g=dl[c-BO];
        partial[n*PARAM+c]=g;
    }
}

__global__ void reduce(const float *partial, float *dw, float *weights, bool step) {
    int i=threadIdx.x+blockIdx.x*blockDim.x;
    if(i>=PARAM) return;
    double g=0;
    for(int n=0;n<TRAIN;++n) g+=partial[n*PARAM+i];
    dw[i]=float(g);
    if(step) weights[i]-=.002f*dw[i]/TRAIN;
}

float* alloc(size_t n) {
    float *p;
    GPU(cudaMalloc(&p,n*sizeof(float)));
    return p;
}

int main() {
    cudaDeviceProp prop;
    GPU(cudaGetDeviceProperties(&prop,0));
    if(prop.major<8) return 3;
    constexpr int total = PARAM+480+TRAIN*97+TEST*103+TRAIN*FEATURES+PARAM;
    std::vector<float> data(total);
    int off=0;
    for(const char *name: {"part0.bin","part1.bin"}) {
        int count=off ? total/2 : (total+1)/2;
        std::ifstream stream(name,std::ios::binary);
        if(!stream.read(reinterpret_cast<char*>(data.data()+off),4*count) || stream.peek()!=EOF)
            return 4;
        off+=count;
    }
    for(float value:data) if(!std::isfinite(value)) return 5;
    const int fit=PARAM+480, labels=fit+TRAIN*FEATURES, test=labels+TRAIN;
    const int expected=test+TEST*97, expected_dx=expected+TEST*6, expected_dw=expected_dx+TRAIN*FEATURES;
    for(int n=0;n<TRAIN;++n)
        if(data[labels+n]<0 || data[labels+n]>=6 || data[labels+n]!=int(data[labels+n])) return 6;
    float *w=alloc(total), *out=alloc(TEST*6), *dx=alloc(TRAIN*FEATURES);
    float *dw=alloc(PARAM), *partial=alloc(PARAM*TRAIN), *ce=alloc(TRAIN);
    GPU(cudaMemcpy(w,data.data(),4*total,cudaMemcpyHostToDevice));
    auto forward=[&](){paired<false><<<TEST,32>>>(w+test,nullptr,w,out,nullptr,nullptr,nullptr);};
    auto back=[&](){
        paired<true><<<TRAIN,32>>>(w+fit,w+labels,w,out,ce,dx,partial);
        reduce<<<(PARAM+127)/128,128>>>(partial,dw,w,false);
    };
    auto copy=[&](float* src,int n){
        std::vector<float> result(n);
        GPU(cudaMemcpy(result.data(),src,4*n,cudaMemcpyDeviceToHost));
        for(float v:result) if(!std::isfinite(v)) exit(7);
        return result;
    };
    auto diff=[&](float *src,int n,int base){
        float err=0;
        auto result=copy(src,n);
        for(int j=0;j<n;++j) err=std::max(err,std::abs(result[j]-data[base+j]));
        return err;
    };
    auto mean_loss=[&](){
        double sum=0;
        for(float v:copy(ce,TRAIN)) sum+=v;
        return sum/TRAIN;
    };
    auto timing=[&](auto run){
        cudaEvent_t start,end;
        GPU(cudaEventCreate(&start));
        GPU(cudaEventCreate(&end));
        for(int i=0;i<4;++i) run();
        GPU(cudaEventRecord(start));
        for(int i=0;i<100;++i) run();
        GPU(cudaEventRecord(end));
        GPU(cudaEventSynchronize(end));
        float ms;
        GPU(cudaEventElapsedTime(&ms,start,end));
        GPU(cudaEventDestroy(start));
        GPU(cudaEventDestroy(end));
        return ms/100;
    };
    float fms=timing(forward);
    auto scores=copy(out,6*TEST);
    float fe=diff(out,TEST*6,expected);
    int changes=0,hits=0;
    for(int n=0;n<TEST;++n) {
        auto winner=[](float *p){return std::max_element(p,p+6)-p;};
        int pred=winner(scores.data()+6*n);
        changes+=pred!=winner(data.data()+expected+6*n);
        hits+=pred==int(data[test+TEST*FEATURES+n]);
    }
    float bms=timing(back);
    float xe=diff(dx,TRAIN*FEATURES,expected_dx), we=diff(dw,PARAM,expected_dw);
    double base=mean_loss();
    reduce<<<(PARAM+127)/128,128>>>(partial,dw,w,true);
    back();
    double updated=mean_loss();
    printf("{\"gpu\":\"%s\",\"blocks_test\":%d,\"fit\":%d,\"correct\":%d,"
           "\"changed\":%d,\"max_logit\":%.10g,\"max_input_grad\":%.10g,"
           "\"max_weight_grad_sum\":%.10g,\"initial_ce\":%.12g,\"updated_ce\":%.12g,"
           "\"test_gpu_ms\":%.8g,\"fit_vjp_gpu_ms\":%.8g,\"repeats\":100}\n",
           prop.name,TEST,TRAIN,hits,changes,fe,xe,we,base,updated,fms,bms);
    for(float *p:{w,out,dx,ce,dw,partial}) GPU(cudaFree(p));
    return (updated<base && fe<.001 && xe<.01 && we<.05 && changes==0) ? 0:8;
}
