// Exhaustive integer support comparison at each grid triple. See PHASE_POLYGON_ZH.md.
#include <algorithm>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <stdexcept>
#include <vector>

using I = std::int64_t;
constexpr I K = 1000000;

std::vector<I> read(int size, I bound) {
    std::vector<I> data(size);
    if (!std::cin.read(reinterpret_cast<char *>(data.data()), size * sizeof(I))) {
        throw std::runtime_error("incomplete input");
    }
    for (I v : data) {
        if (v < -bound || v > bound) throw std::runtime_error("integer domain");
    }
    return data;
}

int main(int argc, char **argv) {
    if (argc != 4) throw std::runtime_error("expected n radius milli");
    const int n = std::stoi(argv[1]), r = std::stoi(argv[2]), k = 4*r;
    const I m = std::stoi(argv[3]);
    if (n < 4 || n > 384 || r < 1 || r > 6 || m <= -1000 || m >= 1000)
        throw std::runtime_error("grid");
    const int size = n*n*k;
    const auto cosines = read(3*n, K);
    const auto x = read(k, r), y = read(k, r);
    const auto h = read(size, 2000000000);
    const auto u = read(size, 4000000000), w = read(size, 4000000000);
    if (std::cin.peek() != EOF) throw std::runtime_error("unused data");
    std::vector<I> best(k, 2000000000000000000LL);
    for (int v=0; v<n; ++v) for (int a=0; a<n; ++a) {
        const int i0=(v*n+a)*k;
        for (int b=0; b<n; ++b) {
            const int j0=(a*n+b)*k;
            const I q=cosines[v+a], t=cosines[v+a+b];
            const I d=3*K+m*(cosines[v]+q+t)/1000;
            const I f=m*(t-cosines[a+b])/1000;
            const I l=m*(q+t-cosines[a]-cosines[a+b])/1000;
            for (int i=0; i<k; ++i) {
                const I first=y[i]*d-x[i]*l, second=-x[i]*f;
                I worst=0;
                for (int j=j0; j<j0+k; ++j) {
                    const I z=first*u[j]+second*w[j];
                    worst=std::max(worst,std::max(z,-z));
                }
                best[i]=std::min(best[i],r*d*h[i0+i]-worst);
            }
        }
    }
    for (I v:best) std::cout<<v<<'\n';
}
