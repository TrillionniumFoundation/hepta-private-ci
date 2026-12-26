/* Compare one in-memory down projection on pinned, local, short inputs. */
#define TESTING
#include "run.c"
#include <stdint.h>

enum { WIDTH = 64, HIDDEN = 172, CELLS = WIDTH * HIDDEN, LIMIT = 512 };

static int get_word(void) {
    uint16_t token;
    if (fread(&token, sizeof(token), 1, stdin) != 1) return -1;
    return token;
}

static void send_scores(const float *s) {
    for (int i = 0; i < LIMIT; ++i) if (!isfinite(s[i])) exit(10);
    if (fwrite(s, sizeof(*s), LIMIT, stdout) != LIMIT) exit(11);
}

int main(int argc, char **argv) {
    if (argc != 2 || sizeof(float) != 4 || sizeof(int) != 4) return 1;
    Transformer m;
    build_transformer(&m, argv[1]);
    Config c = m.config;
    if (c.dim != WIDTH || c.hidden_dim != HIDDEN || c.n_layers != 5 ||
        c.n_heads != 8 || c.n_kv_heads != 4 || c.vocab_size != LIMIT ||
        c.seq_len != LIMIT) return 2;
    int context[201] = {1};
    for (int i = 0; i < 200; ++i) {
        float *logits = forward(&m, context[i], i);
        send_scores(logits);
        context[i+1] = sample_argmax(logits, LIMIT);
    }
    float *w = malloc(sizeof(float)*5*CELLS);
    if (w == NULL) return 3;
    memcpy(w, m.weights.w2, sizeof(float)*5*CELLS);
    for (int i = 0; i < CELLS; ++i) {
        float delta;
        if (fread(&delta, sizeof(float), 1, stdin) != 1 || !isfinite(delta)) return 4;
        w[4*CELLS+i] += delta;
    }
    m.weights.w2 = w;
    for (int i = 0; i < 200; ++i) send_scores(forward(&m, context[i], i));
    const int count = get_word();
    if (count < 1 || count > 20000) return 5;
    for (int k = 0; k < count; ++k) {
        int length = get_word();
        if (length < 2 || length > 256) return 6;
        for (int i = 0; i < length; ++i) {
            int token = get_word();
            if (token < 0 || token >= LIMIT || (i == 0 && token != 1)) return 7;
            float *result = forward(&m, token, i);
            if (i == length-1) send_scores(result);
        }
    }
    if (getchar() != EOF || ferror(stdin)) return 8;
    free(w);
    free_transformer(&m);
    return fflush(stdout) == 0 ? 0 : 9;
}
