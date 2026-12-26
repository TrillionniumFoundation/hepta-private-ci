/* Build only against the reviewed run.c using tiny_verify.py. Read a single
   172-by-64 additive change on stdin. Use only our short, fixed public probes. */
#define TESTING
#include "run.c"

int main(int argc, char **argv) {
    if (argc != 4 || strlen(argv[3]) > 508 || sizeof(int) != 4 || sizeof(float) != 4)
        return 1;
    Transformer m;
    Tokenizer t;
    build_transformer(&m, argv[1]);
    build_tokenizer(&t, argv[2], 512);
    if (m.config.dim != 64 || m.config.hidden_dim != 172 || m.config.n_layers != 5 ||
        m.config.vocab_size != 512 || m.config.seq_len != 512) return 2;
    const int cells = 172 * 64;
    float *copy = malloc(5 * cells * sizeof(float));
    if (!copy) return 3;
    memcpy(copy, m.weights.w2, 5 * cells * sizeof(float));
    for (int j = 0; j < 172; ++j) {
        for (int d = 0; d < 64; ++d) {
            float change;
            if (fread(&change, sizeof(float), 1, stdin) != 1 || !isfinite(change)) return 4;
            copy[4 * cells + 172 * d + j] += change;
        }
    }
    if (getchar() != EOF) return 5;
    m.weights.w2 = copy;
    int ids[512], n;
    encode(&t, argv[3], 1, 0, ids, &n);
    if (n < 1 || n > 512) return 6;
    if (!*argv[3]) n = 200;
    for (int i = 0; i < n; ++i) {
        float *logits = forward(&m, ids[i], i);
        if (fwrite(&ids[i], sizeof(int), 1, stdout) != 1 ||
            fwrite(m.state.hb, sizeof(float), 172, stdout) != 172 ||
            fwrite(logits, sizeof(float), 512, stdout) != 512) return 7;
        if (!*argv[3]) ids[i+1] = sample_argmax(logits, 512);
    }
    free(copy);
    free_tokenizer(&t);
    free_transformer(&m);
    return fflush(stdout) != 0;
}
