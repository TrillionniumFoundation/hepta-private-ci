// Fixed geometry of the 34-file paired panels. No additional global workspace.
static_assert(D==128 && B==24 && T==128 && V==256 && TILE==256);

__global__ void read_embedding(const U* x,const float* p,F out){
    int i=blockIdx.x*blockDim.x+threadIdx.x,j=i/D;
    out[i]=p[x[j+j/T]*D+i%D];
}

// One CTA owns all channels of one byte. Eight warps scan disjoint,
// contiguous strips. Ballot gives ascending token indices in each strip.
// Only matching tokens read the D-dimensional gradient.
__global__ void ordered_embedding(const U* x,F g,const float* delta){
    constexpr int warps=TILE/32, strip=N/warps;
    static_assert(N%(32*warps)==0 && D<=TILE);
    __shared__ float partial[warps][D];
    int d=threadIdx.x, w=d/32, lane=d%32, token=blockIdx.x;
    float acc[D/32]={};
    for(int start=w*strip; start<(w+1)*strip; start+=32){
        int j=start+lane;
        unsigned hits=__ballot_sync(0xffffffffu,x[j+j/T]==token);
        while(hits){
            int row=start+__ffs(int(hits))-1;
            #pragma unroll
            for(int k=0;k<D/32;k++)
                acc[k]=__fadd_rn(acc[k],delta[row*D+lane+32*k]);
            hits&=hits-1;
        }
    }
    #pragma unroll
    for(int k=0;k<D/32;k++)partial[w][lane+32*k]=acc[k];
    __syncthreads();
    if(d<D){
        float sum=0.f;
        #pragma unroll
        for(int k=0;k<warps;k++)sum=__fadd_rn(sum,partial[k][d]);
        g[token*D+d]=sum;  // Also writes zero for absent bytes.
    }
}

// One thread per (parameter, channel). The preceding kernel stored
// partial[parameter][batch][channel] in the block's retired scratch space.
__global__ void ordered_dynamics(const float* partial,F g){
    int i=threadIdx.x;
    float sum=0.f;
    #pragma unroll
    for(int b=0;b<B;b++)
        sum=__fadd_rn(sum,partial[(i/D*B+b)*D+i%D]);
    g[i]=sum;
}
