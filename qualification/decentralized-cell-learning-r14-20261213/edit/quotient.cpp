// Compiled against R13's exact integer moments for this bounded replay.
#include "moments.cpp"
#include <numeric>
#include <cmath>

namespace {
constexpr int Max = O2 + 256;
double score(const int32_t *c, int k, const double *p, int mixed) {
    auto r = c + k*Q;
    auto n = std::accumulate(r, r + Q, 0);
    if (!n) return 0.;
    if (!mixed) {
        double s = 0.;
        for (int j=0; j<Q; ++j) {
            double d = (r[j]+1.)/(n+Q)-p[j];
            s += d*d*r[j];
        }
        return s;
    }
    const auto a = c + L.a[k]*Q, b = c + L.b[k]*Q;
    const auto total = c + D*Q;
    int na = std::accumulate(a,a+Q,0)-n, nb=std::accumulate(b,b+Q,0)-n;
    int neither = std::accumulate(total,total+Q,0)-n-na-nb;
    double normal = 1./(n+2)+1./(na+2)+1./(nb+2)+1./(neither+2);
    double s=0., direct=0.;
    for(int j=0; j<Q; ++j){
        double bias = 2*p[j];
        double d=(r[j]+bias)/(n+2)-(a[j]-r[j]+bias)/(na+2)
                  -(b[j]-r[j]+bias)/(nb+2)+(total[j]-a[j]-b[j]+r[j]+bias)/(neither+2);
        s+=d*d;
        double h=r[j]-n*p[j];
        direct+=h*h;
    }
    return ((na&&nb&&neither) ? s/normal : 0.)+.05*direct/(n+8);
}
}
// Caller uses trusted arrays with 61 binary indicators, 27 classes and at most 256 products.
extern "C" int quotient(const int32_t *cache, int mixed, int products,
                         int32_t *ids, int32_t *mapping, int32_t *representative) {
    if (products<0 || products>256) return -1;
    const auto c=cache+S;
    if (cache[0]<=0) return -1;
    double p[Q], s[P];
    for(int j=0; j<Q; ++j) p[j]=double(c[D*Q+j])/cache[0];
    int ranks[P-O2];
    for(int k=O2; k<P; ++k){
        s[k]=score(c,k,p,mixed);
        ranks[k-O2]=k;
    }
    std::partial_sort(ranks,ranks+products,ranks+P-O2,[&](int a,int b) {
        return s[a]!=s[b] ? s[a]>s[b] : a<b;
    });
    std::iota(ids,ids+O2,0);
    std::copy(ranks,ranks+products,ids+O2);
    int count=0;
    int norm[Max];
    for(int j=0;j<O2+products;++j){
        int k=ids[j];
        int diagonal = cache[L.rank(k,k)];
        if(!diagonal) { mapping[j]=-1; continue; }
        int u=0;
        while(u<count && (norm[u]!=diagonal || cache[L.rank(k,representative[u])]!=diagonal)) ++u;
        if(u==count){
            representative[count]=k;
            norm[count++]=diagonal;
        }
        mapping[j]=u;
    }
    return count;
}
