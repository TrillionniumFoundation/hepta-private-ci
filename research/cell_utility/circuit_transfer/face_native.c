/* Synthetic public trace driver only. Actions are never executed. */
#define TESTING
#include "run.c"

static int read_items(void *buf, size_t size, size_t n) {
    return fread(buf, size, n, stdin) == n;
}

int main(void) {
    if (sizeof(int) != 4 || sizeof(float) != 4 || sizeof(unsigned long long) != 8) return 1;
    Transformer t;
    build_transformer(&t, "stories260K.bin");
    if (t.config.dim != 64 || t.config.vocab_size != 512 || t.config.seq_len != 512) return 2;
    int mode, factor, rows;
    if (!read_items(&mode, 4, 1) || !read_items(&factor, 4, 1) || !read_items(&rows, 4, 1) ||
        mode < 0 || mode > 4 || (factor != 1 && factor != 4 && factor != 16) ||
        rows < 1 || rows > 10000) return 3;
    int width = mode == 2 || mode == 3 ? 129 : 65;
    float weights[2 * 129 * 64], shuffled[512 * 64];
    if (mode == 3) {
        int seen[512] = {0};
        for (int j = 0; j < 512; ++j) {
            int choice;
            if (!read_items(&choice, 4, 1) || choice < 0 || choice >= 512 || seen[choice]++) return 4;
            memcpy(shuffled+j*64, t.weights.token_embedding_table+choice*64, 64*sizeof(float));
        }
        /* Keep wcls pointing to the pinned original table. */
        t.weights.token_embedding_table = shuffled;
    }
    if (mode < 4 && !read_items(weights, 4, 2 * width * 64)) return 5;
    for (int row = 0; row < rows; ++row) {
        int n, token;
        unsigned long long bits;
        if (!read_items(&bits, 8, 1) || !read_items(&n, 4, 1) || n < 1 || n > 512) return 6;
        for (int j = 0; j < n; ++j) {
            if (!read_items(&token, 4, 1) || token < 0 || token >= 512 || (!j && token != 1)) return 7;
            forward(&t, token, j);
        }
        if (mode < 4) {
            float x[129], residual[64];
            int at = 0, role = bits & 1ull;
            if (mode != 1) {
                for (int j = 0; j < 64; ++j) x[at++] = (float)((bits >> j) & 1ull);
            }
            if (mode != 0) {
                for (int j = 0; j < 64; ++j) {
                    x[at++] = (t.state.x[j]/t.weights.rms_final_weight[j])*(factor/8.0f);
                }
            }
            x[at++] = 1.0f;
            if (at != width) return 8;
            matmul(residual, x, weights+role*64*width, width, 64);
            rmsnorm(t.state.x, residual, t.weights.rms_final_weight, 64);
            matmul(t.state.logits, t.state.x, t.weights.wcls, 64, 512);
        }
        if (fwrite(t.state.logits, 4, 512, stdout) != 512) return 9;
    }
    free_transformer(&t);
    return getchar() != EOF || fflush(stdout) != 0;
}
