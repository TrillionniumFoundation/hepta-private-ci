#include "sqlite_owned_v7_internal.h"

int hso7_create_guarded(const unsigned char *filename, size_t bytes,
                        const uint64_t owner[2], const uint64_t database[2],
                        void *context, hso7_commit_allowed_fn allowed,
                        hso7_commit_fence_fn fence, hso7_session **output) {
    if (output == NULL) return HSO7_INVALID;
    *output = NULL;
    if (context == NULL || allowed == NULL || fence == NULL) return HSO7_INVALID;
    int status = hso7_create(filename, bytes, owner, database, output);
    if (status != HSO7_OK) return status;
    (*output)->commit_context = context;
    (*output)->commit_allowed = allowed;
    (*output)->commit_fence = fence;
    return HSO7_OK;
}

int hso7_fence_commit_gate(hso7_session *s) {
    /* The original unguarded ABI is retained for its independent controls.
     * It does not become a production authority path through this extension. */
    if (s->commit_allowed == NULL) return HSO7_OK;
    int fenced = s->commit_fence(s->commit_context);
    int allowed = s->commit_allowed(s->commit_context);
    if (fenced == 1 && allowed == 0) return HSO7_OK;
    s->quarantine = 1;
    return HSO7_POLICY;
}

int hso7_commit_admitted(hso7_session *s) {
    if (s->commit_allowed == NULL) return HSO7_OK;
    int allowed = s->commit_allowed(s->commit_context);
    if (allowed == 1) return HSO7_OK;
    if (allowed == 0) return HSO7_DENIED;
    /* A callback fault is distinct from a known closed gate. Never call HIA
     * or SQLite recursively from this path, including the commit hook. */
    s->quarantine = 1;
    (void)hso7_fence_commit_gate(s);
    return HSO7_POLICY;
}
