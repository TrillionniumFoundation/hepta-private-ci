/* Binary action mode only. Pretrained RMS gains and tied table use exact float-to-double conversion. */
#include <math.h>
#include <stdint.h>
#include <stdio.h>

static int load(void *p, size_t size, size_t count) {
    return fread(p, size, count, stdin) == count;
}

int main(void) {
    double gamma[64], table[512][64], theta[2][65][64];
    uint32_t count;
    if (sizeof(double) != 8 || !load(gamma, 8, 64) || !load(table, 8, 512*64) ||
        !load(theta, 8, 2*65*64) || !load(&count, 4, 1) || count > 10000) return 1;
    while (count-- > 0) {
        uint64_t key;
        if (!load(&key, 8, 1)) return 2;
        int role = (int)(key & 1);
        double v[64], ss = 0;
        for (int d=0; d<64; ++d) {
            v[d] = theta[role][64][d];
            for (int j=0; j<64; ++j) {
                if ((key >> j) & 1) v[d] += theta[role][j][d];
            }
            ss += v[d]*v[d];
        }
        double scale = sqrt(ss/64.0+1e-5);
        for (int d=0; d<64; ++d) v[d] = gamma[d]*(v[d]/scale);
        double logits[512];
        for (int c=0; c<512; ++c) {
            double z = 0;
            for (int d=0; d<64; ++d) z += v[d]*table[c][d];
            if (!isfinite(z)) return 3;
            logits[c] = z;
        }
        if (fwrite(logits, 8, 512, stdout) != 512) return 4;
    }
    return getchar() != EOF || fflush(stdout) != 0;
}
