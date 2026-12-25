// Reuse the checked table evaluator. The two branch values below are computed analytically.
#include "restart_native.cpp"
#include <algorithm>
#include <vector>

namespace {
constexpr int alphabet = 65;
constexpr double gap = .003;

inline double option(double a, const Params &p) {
    if (a <= 0.) return 0.;
    if (a >= p.edge) return (a - .5 * w) / (1. - p.b);
    const double y = 2 * a / (1 + std::sqrt(1 - 2 * p.b * a / w));
    return y * y / (2 * w);
}
}

extern "C" int read_selectors(const double *observations, const int *lags, const double *head,
                              const double *bias, const double *fixed, const double *table,
                              double *out, double *report, int rows, int steps, int cells) {
    if (!observations || !lags || !head || !bias || !fixed || !table || !out || !report ||
        rows < 1 || steps < 1 || steps > 1024 || cells < 1 || cells > 100000 ||
        (static_cast<idx>(rows) * steps) > (1 << 24))
        return -1;
    const Params p(fixed);
    const double base = fixed[7], slope = fixed[8];
    const double factor = (1 - p.b) / (gap * slope);
    std::vector<double> drive(cells), recover(cells);
    for (int i=0; i<4*cells; i++) {
        if (lags[i] < -1 || lags[i] >= alphabet) return -2;
    }
    double peak = 0., high = 0., low = 1., off = 0., sum = 0., peakerr = 0.;
    for (int row=0; row<rows; row++) {
        std::fill(drive.begin(), drive.end(), 0.);
        std::fill(recover.begin(), recover.end(), 0.);
        for (int t=0; t<steps; t++) {
            const idx step = static_cast<idx>(row) * steps+t;
            double *score = out+step*alphabet;
            std::copy_n(bias,alphabet,score);
            for (int i=0; i<cells; i++) {
                double margin = .5;
                for (int j=0; j<4; j++) {
                    const int c = lags[4*i+j];
                    if (c < 0) break;
                    margin -= 1. - (t >= j ? observations[(step-j)*alphabet+c] : 0.);
                }
                const double a = .007 + .013 * std::tanh(4. * margin+drive[i]);
                const double r = option(a,p);
                const double up = base+slope*r, down = base+slope*option(a-gap,p);
                // Only the two absolute boundary messages reach the readout.
                const double value = factor*(up-down);
                if (!(value>=-1.e-10 && value<=1.+1.e-10)) return -3;
                const double z = (r-p.center)/p.L;
                if (!(z>=-.5 && z<=1.)) return -4;
                const auto pair = features(table,z,0);
                recover[i] = .875*recover[i]+.125*pair.c;
                drive[i] = .24*pair.p-.25*recover[i];
                peak = std::max(peak,std::abs(drive[i]));
                low = std::min(low,z);
                high = std::max(high,z);
                off += value==0.;
                sum += value;
                peakerr = std::max(peakerr,std::min(std::abs(value),std::abs(value-1.)));
                if (value!=0.) {
                    for (int c=0; c<alphabet; c++)
                        score[c] += value * head[i*alphabet+c];
                }
            }
        }
    }
    report[0] = peak;
    report[1] = low;
    report[2] = high;
    report[3] = off;
    report[4] = sum;
    report[5] = peakerr;
    return 0;
}
