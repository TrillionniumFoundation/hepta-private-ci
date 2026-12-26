// Prefix (R, WIDTH, PARTS, dot and reduce_rows) comes from cuda_hx.py.
extern "C" __global__ void __launch_bounds__(WIDTH*PARTS) forward_lif(
        const R* pre, const R* w, R* spikes, R* tape, int t) {
    constexpr int H = WIDTH, S = PARTS;
    __shared__ R z[H], part[H*S];
    const int q = threadIdx.x % H, s = threadIdx.x / H;
    R row[H/S];
    #pragma unroll
    for (int j = 0; j < H/S; ++j) row[j] = w[(j*S+s)*H+q];
    R u = 0;
    if (!s) z[q] = 0;
    __syncthreads();
    for (int j = 0; j < t; ++j) {
        part[threadIdx.x] = dot<H,S>(z,row,s);
        __syncthreads();
        if (!s) {
            const int i = (blockIdx.x*t+j)*H+q;
            const R v = R(.75)*u + pre[i] + reduce_rows<H,S>(part,q);
            z[q] = v >= R(1) ? R(1) : R(0);
            u = v - z[q];  // Subtractive reset, including its gradient.
            spikes[i] = z[q];
            const R g = v <= R(1) ? v : R(2)-v;
            tape[i] = g > R(0) ? g : R(0);
        }
        __syncthreads();
    }
}

extern "C" __global__ void __launch_bounds__(WIDTH*PARTS) backward_lif(
        const R* dz, const R* wt, const R* tape, R* du, int t) {
    constexpr int H = WIDTH, S = PARTS;
    __shared__ R adj[H], part[H*S];
    const int q = threadIdx.x % H, s = threadIdx.x / H;
    R row[H/S];
    #pragma unroll
    for (int j = 0; j < H/S; ++j) row[j] = wt[(j*S+s)*H+q];
    R membrane = 0, feedback = 0;
    for (int j = t-1; j >= 0; --j) {
        if (!s) {
            const int i = (blockIdx.x*t+j)*H+q;
            const R g = tape[i];
            const R a = (dz[i]+feedback)*g + membrane*(R(1)-g);
            adj[q] = a;
            du[i] = a;
            membrane = R(.75)*a;
        }
        __syncthreads();
        part[threadIdx.x] = dot<H,S>(adj,row,s);
        __syncthreads();
        if (!s) feedback = reduce_rows<H,S>(part,q);
    }
}
