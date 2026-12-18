// Causal linearized eligibility at zero feedback. No labels or future values.
#include <algorithm>

extern "C" void forward_trace(int n, const unsigned char* ids, const double* prev,
                              const double* lower, double* trace,
                              double lag, double eta, double in, double part) {
    constexpr int H=16, V=65, D=H+V;
    for (int row=0; row<n; ++row) {
        double s[D]={}, a[D]={}, m[D]={};
        for (int t=0; t<128; ++t) {
            const int i=row*128+t;
            double k[D];
            if (lower) {
                std::copy_n(lower+i*D,D,k);
            } else {
                std::fill_n(k,V,0.);
                k[ids[i]]=1.;
                std::copy_n(prev+i*H,H,k+V);
            }
            for (int q=0; q<D; ++q) {
                trace[i*D+q]=m[q];
                const double next=lag*s[q]+.38*a[q]+in*k[q];
                a[q]=.848*a[q]+eta*s[q];
                s[q]=next;
                m[q]=(part==1. ? 0. : .35)*m[q]+part*next;
            }
        }
    }
}
