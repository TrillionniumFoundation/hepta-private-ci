/* Test-only verifier for fixed public token sequences. Compile with pinned run.c. */
#define TESTING
#include "run.c"
int main(void) {
    if (sizeof(float) != 4 || sizeof(int) != 4) return 1;
    Transformer t;
    build_transformer(&t, "stories260K.bin");
    if (t.config.dim != 64 || t.config.hidden_dim != 172 || t.config.n_layers != 5 ||
        t.config.vocab_size != 512 || t.config.seq_len != 512) return 2;
    const int size = 64 * 172;
    float *w = malloc(5 * size * sizeof(float));
    if (w == NULL) return 3;
    memcpy(w, t.weights.w2, 5 * size * sizeof(float));
    for (int j = 0; j < 172; ++j) {
        for (int i = 0; i < 64; ++i) {
            float delta;
            if (fread(&delta, 4, 1, stdin) != 1 || !isfinite(delta)) return 4;
            w[4 * size + i * 172 + j] += delta;
        }
    }
    t.weights.w2 = w;
    int count;
    if (fread(&count, 4, 1, stdin) != 1 || count < 1 || count > 10000) return 5;
    while (count-- > 0) {
        int length, token;
        if (fread(&length, 4, 1, stdin) != 1 || length < 1 || length > 512) return 6;
        for (int pos = 0; pos < length; ++pos) {
            if (fread(&token, 4, 1, stdin) != 1 || token < 0 || token >= 512 ||
                (!pos && token != 1)) return 7;
            /* At position p only 0..p are visited. All have been reset by this sequence. */
            forward(&t, token, pos);
        }
        if (fwrite(t.state.logits, 4, 512, stdout) != 512) return 8;
    }
    free(w);
    free_transformer(&t);
    return getchar() != EOF || fflush(stdout) != 0;
}
