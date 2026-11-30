// Conditional uniform timing with counts stratified by trial, window and current level.
#include <algorithm>
#include <cstdint>
#include <numeric>
#include <random>
#include <vector>

struct Window {
    std::vector<int> slots[2];
    int count[2]{0,0};
};

extern "C" int64_t simulate(int reps, uint64_t seed, int n_obs, const int64_t* real,
    int n_pred, const double* pred, int fs, int n_ticks, const uint8_t* tags,
    int n_tol, const double* tol, int* output) {
    const int samples_in_tick=fs/200, min_gap=fs/500;
    std::vector<Window> windows((n_ticks-10+39)/40);
    for (int tick=10;tick<n_ticks;++tick)
        windows[(tick-10)/40].slots[tags[tick]].push_back(tick);
    for (int j=0;j<n_obs;++j) {
        const int tick=real[j]/samples_in_tick;
        windows[(tick-10)/40].count[tags[tick]]++;
    }
    windows.erase(std::remove_if(windows.begin(),windows.end(),[](const auto& w){
        return w.count[0]+w.count[1]==0;
    }),windows.end());
    std::mt19937_64 rng(seed);
    std::vector<int64_t> draw(n_obs);
    int64_t proposals=0;
    for (int r=0;r<reps;++r) {
        bool trial_ok=false;
        while (!trial_ok) {
            ++proposals;
            trial_ok=true;
            int offset=0;
            for (auto& w:windows) {
                auto first=draw.begin()+offset;
                int nw=w.count[0]+w.count[1];
                // Conditional on prescribed counts, independent category draws
                // are uniform. Reject whole within-window configuration on a
                // duplicate or refractory violation. Each admissible sorted
                // configuration has the same count[0]! * count[1]! preimages.
                bool ok=false;
                int attempts=0;
                while (!ok) {
                    if (++attempts>10000000) return -1;
                    int k=offset;
                    for (int c=0;c<2;++c) {
                        if (!w.count[c]) continue;
                        std::uniform_int_distribution<int> uniform(0,w.slots[c].size()*samples_in_tick-1);
                        for (int j=0;j<w.count[c];++j) {
                            int v=uniform(rng);
                            draw[k++]=w.slots[c][v/samples_in_tick]*samples_in_tick+(v%samples_in_tick);
                        }
                    }
                    std::sort(first,first+nw);
                    ok=std::adjacent_find(first,first+nw,[&](auto a,auto b){
                        return b-a<min_gap;
                    })==first+nw;
                }
                if (offset && draw[offset]-draw[offset-1]<min_gap) {trial_ok=false;break;}
                offset+=nw;
            }
        }
        for (int k=0;k<n_tol;++k) {
            int i=0,j=0,m=0;
            while (i<n_pred && j<n_obs) {
                double dt=pred[i]-double(draw[j])/fs;
                if (dt < -tol[k]) ++i;
                else if (dt>tol[k]) ++j;
                else {++i;++j;++m;}
            }
            output[r*n_tol+k]=m;
        }
    }
    return proposals;
}
