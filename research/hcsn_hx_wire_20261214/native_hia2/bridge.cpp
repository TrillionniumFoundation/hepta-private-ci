// C++ owns loops, buffer layout, indexing, pair decoding and scheduling.
// Arithmetic in hx2_* is supplied by the HIA shared object or a checked C++ control.
#include <algorithm>
#include <array>
#include <cstdint>
#include <vector>

using I = std::int64_t;
static constexpr I Q = I(1) << 27, S = I(1) << 31;
static constexpr int H = 16, K = 10;
static constexpr I REST = 42949673;
extern "C" {
I hx2_call(I), hx2_panic(I), hx2_tanh(I), hx2_round(I), hx2_exp(I);
I hx2_wire(I,I), hx2_dx(I,I), hx2_du(I,I), hx2_dm(I,I), hx2_add(I,I), hx2_mean(I,I);
I hx2_state(I,I,I,I,I), hx2_adj(I,I,I,I), hx2_ce(I,I,I,I), hx2_step(I,I,I,I,I);
I hx2_mac(I,I,I), hx2_dot8(I,I,I,I,I,I,I,I,I,I,I,I,I,I,I,I,I);
}

static bool unpack(I z, I &x, I &y) {
    if(z == -(I(1)<<62)) return false;
    y = I(std::uint64_t(z) & (S-1));
    x = (z-y)/S;
    y -= S/2;
    return true;
}

static I dot(int len, const I *x, const I *y, int stride=1) {
    I s=0;
    while(len>=8) {
        s=hx2_dot8(s,x[0],x[1],x[2],x[3],x[4],x[5],x[6],x[7],
          y[0],y[stride],y[2*stride],y[3*stride],y[4*stride],
          y[5*stride],y[6*stride],y[7*stride]);
        len-=8;
        if(len) { x+=8; y+=8*stride; }
    }
    for(int i=0;i<len;i++) s=hx2_mac(s,x[i],y[i*stride]);
    return hx2_round(s);
}

extern "C" int grid(int n, const I *x, I *out) {
    for(int i=0;i<n;++i) {
        if (!unpack(hx2_call(x[i]), out[0], out[2])) return 1;
        if (!unpack(hx2_panic(x[i]), out[1], out[3])) return 2;
        out[4]=hx2_tanh(x[i]);
        out[5]=hx2_exp(x[i]);
        out+=6;
    }
    return 0;
}

// Model/gradients in order win, b, w, out, bias. Gradients of matrix entries
// accumulate entirely in Q54 and round once. Bias gradients accumulate in Q27.
extern "C" int batch(int n, int t, int d, const I *inp, const I *labels,
  const I *param, I *wire, I *logits, I *grad, I *dinput) {
    if(n<=0 || t<=0 || t>1024 || (d!=8 && d!=16)) return 10;
    const int B=d*H, W=B+H, O=W+H*H, Y=O+2*H*K;
    const bool train=grad!=nullptr;
    if(train) std::fill(grad,grad+Y+K,0);
    using Row=std::array<I,H>;
    std::vector<Row> m(t+1), v(t), dc(t), dp(t);
    for(int b=0;b<n;b++) {
        const I *x0=inp+b*t*d;
        I *z=logits+b*K;
        Row x{}, a{};
        x.fill(REST);
        std::array<I,2*H> feat{};
        for(int j=0;j<t;j++) {
            for(int i=0;i<H;i++) {
                if(x[i]>214748365) return 11; // 1.6 in Q27.
                I call, panic;
                if(!unpack(hx2_call(x[i]),call,dc[j][i])) return 12;
                if(!unpack(hx2_panic(x[i]),panic,dp[j][i])) return 13;
                I u=hx2_add(dot(d,x0+j*d,param+i,H),param[B+i]);
                v[j][i]=hx2_tanh(hx2_add(u,dot(H,m[j].data(),param+W+i,H)));
                if(!unpack(hx2_state(x[i],a[i],call,panic,v[j][i]),x[i],a[i])) return 14;
                I msg=hx2_wire(m[j][i],x[i]);
                m[j+1][i]=msg;
                wire[(b*t+j)*H+i]=msg;
                feat[i]=hx2_add(feat[i],msg);
                feat[i+H]=msg;
            }
        }
        for(int i=0;i<H;i++) feat[i]=hx2_mean(feat[i],t);
        for(int k=0;k<K;k++) z[k]=hx2_add(dot(2*H,feat.data(),param+O+k,K),param[Y+k]);
        if(!train) continue;
        std::array<I,K> dy{};
        I top=*std::max_element(z,z+K), den=0;
        for(int k=0;k<K;k++) {
            dy[k]=hx2_exp(z[k]-top);
            den=hx2_add(den,dy[k]);
        }
        if(labels[b]<0 || labels[b]>=K || den<=0) return 15;
        for(int k=0;k<K;k++) {
            dy[k]=hx2_ce(dy[k],den,labels[b]==k ? Q : 0,n);
            grad[Y+k]=hx2_add(grad[Y+k],dy[k]);
            for(int i=0;i<2*H;i++) {
                I &val=grad[O+i*K+k];
                val=hx2_mac(val,feat[i],dy[k]);
            }
        }
        Row dx{}, da{}, dm{}, du{}, mean{};
        for(int i=0;i<H;i++) {
            mean[i]=hx2_mean(dot(K,dy.data(),param+O+i*K),t);
            dm[i]=dot(K,dy.data(),param+O+(H+i)*K);
        }
        for(int j=t-1;j>=0;j--) {
            for(int i=0;i<H;i++) {
                dm[i]=hx2_add(dm[i],mean[i]);
                dx[i]=hx2_dx(dx[i],dm[i]);
                du[i]=hx2_du(dx[i],v[j][i]);
                if(!unpack(hx2_adj(dx[i],da[i],dc[j][i],dp[j][i]),dx[i],da[i])) return 16;
                grad[B+i]=hx2_add(grad[B+i],du[i]);
            }
            for(int i=0;i<H;i++) {
                dm[i]=hx2_dm(dm[i],dot(H,du.data(),param+W+i*H));
                for(int l=0;l<H;l++) {
                    I &val=grad[W+i*H+l];
                    val=hx2_mac(val,m[j][i],du[l]);
                }
            }
            for(int i=0;i<d;i++) {
                if(dinput) dinput[(b*t+j)*d+i]=dot(H,du.data(),param+i*H);
                for(int l=0;l<H;l++) {
                    I &val=grad[i*H+l];
                    val=hx2_mac(val,x0[j*d+i],du[l]);
                }
            }
        }
    }
    if(train) for(int j=0;j<Y;j++)
        if(j<B || j>=W) grad[j]=hx2_round(grad[j]);
    return 0;
}

extern "C" int update(int count, I *param, I *velocity, const I *grad, I lr, I momentum) {
    for(int i=0;i<count;++i) {
        if(!unpack(hx2_step(param[i],velocity[i],grad[i],lr,momentum),
                   param[i],velocity[i])) return 20;
    }
    return 0;
}
