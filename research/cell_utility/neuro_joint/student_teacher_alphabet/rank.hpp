#pragma once
#include <array>
#include <vector>

namespace alphabet {
using Row = std::array<int,4>;

inline int choose(int n,int k) {
    if (k==0) return 1;
    if (k==1) return n;
    if (k==2) return n*(n-1)/2;
    return n*(n-1)*(n-2)/6;
}
inline int size(int n,int d) { return choose(n+d-1,d-1); }
inline int rank(const Row& a,int d) {
    int t=0,out=0;
    for (int i=0;i<d-1;i++) {
        t+=a[i];
        out+=choose(t+i,i+1);
    }
    return out;
}
inline std::vector<Row> rows(int n,int d) {
    std::vector<Row> result(size(n,d));
    for (int i=0;i<=n;i++)
        for (int j=0;j<=(d>=3 ? n-i:0);j++)
            for (int k=0;k<=(d>=4 ? n-i-j:0);k++) {
                Row a{i,j,k,0};
                a[d-1]=n-i-j-k;
                result[rank(a,d)]=a;
            }
    return result;
}
}
