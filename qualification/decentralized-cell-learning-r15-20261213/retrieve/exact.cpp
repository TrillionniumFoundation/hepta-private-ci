#include <cstdint>
#include <cmath>
#include <algorithm>
#include <limits>

using U = std::uint8_t;
using Bits = std::uint64_t;

static inline Bits pack(const U* p) {
    Bits v=0;
    for (int i=0;i<61;i++) v |= Bits(p[i])<<i;
    return v;
}
extern "C" void build(const U* data, Bits* bits, int n) {
    for (int i=0;i<n;i++) bits[i]=pack(data+61*i);
}

static inline U winner(const double* scores,int c) {
    int best=0;
    for (int j=1;j<c;j++) if (scores[j]>scores[best]) best=j;
    return U(best);
}

template<bool Binary>
static inline int squared(const U* q,Bits bits,const void* bank,int i) {
    if constexpr (Binary) {
        return __builtin_popcountll(bits ^ static_cast<const Bits*>(bank)[i]);
    } else {
        const U* p=static_cast<const U*>(bank)+i*61;
        int s=0;
        for (int j=0;j<61;j++) {
            int d=int(q[j])-int(p[j]);
            s+=d*d;
        }
        return s;
    }
}

template<bool Binary>
static U nearest(int mode,const U* q,const void* bank,const U* labels,int n,int c) {
    int dist[5]={65535,65535,65535,65535,65535};
    U votes[5]={};
    int k=mode==1 ? 1:5;
    const Bits bits=Binary ? pack(q):0;
    for (int i=0;i<n;i++) {
        int s=squared<Binary>(q,bits,bank,i);
        if (s>=dist[k-1]) continue;
        int z=k-1;
        while (z>0 && dist[z-1]>s) {
            dist[z]=dist[z-1];votes[z]=votes[z-1];--z;
        }
        dist[z]=s;votes[z]=labels[i];
    }
    if (dist[0]==0 || dist[k-1]==65535) return 255; // outside the purged panels
    if (k==1) return votes[0];
    double out[27]={};
    int m=0;
    while (m<k && (mode!=4 || dist[m]<dist[k-1])) {
        out[votes[m]]+=mode==2 ? 1.:1./std::sqrt(double(dist[m]));
        m++;
    }
    if (mode==4) {
        int count[27]={},total=0;
        for (int i=0;i<n;i++) if (squared<Binary>(q,bits,bank,i)==dist[k-1]) {
            count[labels[i]]++;total++;
        }
        double a=double(k-m)/(double(total)*std::sqrt(double(dist[k-1])));
        for (int j=0;j<c;j++) out[j]+=count[j]*a;
    }
    return winner(out,c);
}

static U network(const U* q,const double* a,const double* b,int c) {
    double h[110]={},out[27]={};
    const double scale=c==10 ? 1./16.:1.;
    for (int i=0;i<61;i++) h[i]=q[i]*scale;
    h[61]=1;
    for (int i=0;i<62;i++) if (h[i]!=0.)
        for (int j=0;j<48;j++) h[62+j]+=h[i]*a[i*48+j];
    for (int i=0;i<110;i++) if (h[i]>0.)
        for (int j=0;j<c;j++) out[j]+=h[i]*b[i*c+j];
    return winner(out,c);
}

extern "C" void infer(int mode,int c,int n,const void* a,const void* b,const U* query,U* out,int m) {
    for (int i=0;i<m;i++) {
        const U* q=query+61*i;
        if (!mode) out[i]=network(q,static_cast<const double*>(a),static_cast<const double*>(b),c);
        else if (c==27) out[i]=nearest<true>(mode,q,a,static_cast<const U*>(b),n,c);
        else out[i]=nearest<false>(mode,q,a,static_cast<const U*>(b),n,c);
    }
}
