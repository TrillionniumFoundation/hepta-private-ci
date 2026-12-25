/* Linked in one test translation unit so the full mandatory validation is identical. */
#include "event_host.c"

/* Replay the same observed action stream, measuring the register with validation.
 * No temporal operations are run. The caller checks every output. */
uint64_t replay_register(const Api *api, const Path *paths, size_t count,
                         const int32_t *x, const Outcome *plan, size_t n, int32_t *out) {
    if (!api || !api->reg || !paths || !x || !plan || !out || count>64 || n>64*640) return 0;
    size_t offset=0;
    for (size_t i=0;i<count;++i) {
        if (paths[i].n<=0 || paths[i].n>640 || (uint64_t)paths[i].n>n-offset) return 0;
        State state[2];
        initial(state,7);
        initial(state+1,9);
        for (int64_t j=0;j<paths[i].n;++j) {
            size_t t=offset+j;
            if (!update(api->reg,state,j==0,plan[t].write,x[t],x[offset],&out[t])) return 0;
        }
        offset+=(size_t)paths[i].n;
    }
    return offset==n?offset:0;
}
