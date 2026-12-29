// Evaluation only. Operate on host buffers. No update or optimizer.
#include <cuda_runtime_api.h>
#include <cublas_v2.h>
#include <cstddef>
#include <cstdint>

namespace {
struct Device {
    float *p = nullptr;
    ~Device() { if (p) cudaFree(p); }
    bool create(size_t n) {return cudaMalloc(reinterpret_cast<void**>(&p),n)==cudaSuccess;}
};
struct Handle {
    cublasHandle_t h = nullptr;
    ~Handle() { if (h) cublasDestroy(h); }
};
}
extern "C" int evaluate(const float* x, const float* w, float* y, int n, int d, int c) {
    if (!x || !w || !y || n < 1 || n > 2048 || d < 1 || d > 4096 || c < 1 || c > 4096)
        return -1;
    const size_t a = n*d*sizeof(float), b = c*d*sizeof(float), k = n*c*sizeof(float);
    Handle op;
    if(cublasCreate(&op.h)!=CUBLAS_STATUS_SUCCESS) return -2;
    if(cublasSetMathMode(op.h,CUBLAS_PEDANTIC_MATH)!=CUBLAS_STATUS_SUCCESS) return -3;
    Device A,B,C;
    if(!A.create(a) || !B.create(b) || !C.create(k)) return -4;
    if(cudaMemcpy(A.p,x,a,cudaMemcpyHostToDevice)!=cudaSuccess ||
       cudaMemcpy(B.p,w,b,cudaMemcpyHostToDevice)!=cudaSuccess) return -5;
    const float alpha=1.0f,beta=0.0f;
    // Row-major y = x w^T. In column-major order y^T = (w^T)^T x^T.
    if(cublasSgemm(op.h,CUBLAS_OP_T,CUBLAS_OP_N,c,n,d,&alpha,
                   B.p,d,A.p,d,&beta,C.p,c)!=CUBLAS_STATUS_SUCCESS) return -6;
    if(cudaMemcpy(y,C.p,k,cudaMemcpyDeviceToHost)!=cudaSuccess) return -7;
    return 0;
}
