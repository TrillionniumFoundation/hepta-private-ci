// Conditional uniform sampling on the acquisition grid with a hard minimum ISI.
#include <algorithm>
#include <cstdint>
#include <random>
#include <vector>

struct Window { std::int64_t start, stop; int count; };

extern "C" long long simulate(int replicates, std::uint64_t seed, int n_observed,
    const std::int64_t* times, int n_model, const double* predictions, int fs,
    std::int64_t end, int gap_samples, int interval_samples, int n_tol, const double* tolerances, int* output) {
    const std::int64_t start = fs/20, width=interval_samples;
    std::vector<Window> bins;
    for (int i=0; i<n_observed; ++i) {
        auto low=start+((times[i]-start)/width)*width;
        if (bins.empty() || bins.back().start!=low) bins.push_back({low,std::min(low+width,end),0});
        ++bins.back().count;
    }
    std::mt19937_64 rng(seed);
    std::vector<std::int64_t> draw(n_observed);
    long long attempts=0;
    for (int r=0;r<replicates;++r) {
        bool rejected;
        do {
            if (++attempts > 1000000LL*replicates) return -1;
            rejected=false;
            int offset=0;
            for (const auto& w:bins) {
                auto hi=w.stop-1-(w.count-1)*(gap_samples-1);
                if (hi-w.start+1<w.count) return -2;
                std::uniform_int_distribution<std::int64_t> uniform(w.start,hi);
                auto begin=draw.begin()+offset;
                // Uniform distinct coordinates in the reduced lattice. Sorting and
                // adding i*(gap-1) is a bijection onto all admissible ordered times.
                do {
                    for (int i=0;i<w.count;++i) draw[offset+i]=uniform(rng);
                    std::sort(begin,begin+w.count);
                } while (std::adjacent_find(begin,begin+w.count)!=begin+w.count);
                for (int i=0;i<w.count;++i) draw[offset+i]+=i*(gap_samples-1);
                if (offset && draw[offset]-draw[offset-1]<gap_samples) {
                    rejected=true; break;
                }
                offset+=w.count;
            }
        } while (rejected);
        for (int j=0;j<n_tol;++j) {
            int i=0,k=0,m=0;
            while (i<n_model && k<n_observed) {
                double dt=predictions[i]-double(draw[k])/fs;
                if (dt < -tolerances[j]) ++i;
                else if (dt > tolerances[j]) ++k;
                else {++i;++k;++m;}
            }
            output[r*n_tol+j]=m;
        }
    }
    return attempts;
}
