/* Single-threaded local HIA adapter for the locked public numerical trials.
   These functions never see future tasks or accept arbitrary modules. */
#include <stddef.h>
#include <stdint.h>
#include <string.h>

typedef uint64_t (*kernel)(const void *,uint64_t,void *,uint64_t,void *,uint64_t);
typedef struct {
    kernel ask, post;
    uint32_t limits[50][11];
    uint32_t req[36], action[2], msg[36], next[28];
    uint32_t n, K, pending, denials, active;
} session;

size_t buffer_size(void) { return sizeof(session); }

int initialize(session *s,kernel ask,kernel post,const uint32_t *prior,size_t words,uint32_t K) {
    if (!s || !ask || !post || !prior || words!=550 || (K!=300 && K!=500)) return -1;
    memset(s,0,sizeof(*s));
    for (unsigned i=0;i<50;i++) {
        uint32_t d=prior[11*i];
        if (d<1 || d>266000) return -2;
        for (unsigned j=1;j<=10;j++) if (prior[11*i+j]>231*d) return -3;
    }
    memcpy(s->limits,prior,sizeof(s->limits));
    s->ask=ask;
    s->post=post;
    s->K=K;
    s->pending=10;
    memcpy(s->req,"Q32A",4);
    s->req[4]=12016;
    memcpy(s->msg,"Q32F",4);
    s->msg[10]=K/20;
    s->active=1;
    return 0;
}

int route(session *s,uint32_t source,uint32_t bin) {
    if (!s || !s->active || s->pending!=10 || s->n>=s->K || source>=10 || bin>=5) return -1;
    const uint32_t *row=s->limits[5*source+bin];
    s->req[1]=s->n+1;
    s->req[2]=source;
    s->req[3]=row[0];
    for (unsigned j=0;j<10;j++) s->req[6+j*3]=row[1+j];
    unsigned char scratch=0;
    if (s->ask(s->req,sizeof(s->req),s->action,sizeof(s->action),&scratch,0)) return -2;
    if (s->action[0]>10 || (s->action[1]!=10 && s->action[1]!=s->action[0])) return -3;
    s->n++;
    s->denials+=s->action[0]!=s->action[1];
    s->pending=s->action[1];
    return (int)(s->pending+256*s->action[0]);
}

int feedback(session *s,uint32_t n,uint32_t peer,uint32_t passed,uint32_t cost) {
    if (!s || !s->active || s->pending>=10) return -1;
    unsigned char scratch=0;
    uint32_t pos=7+3*s->pending, k=s->K/20;
    uint32_t *m=s->msg;
    m[1]=s->n; m[2]=n; m[3]=s->pending; m[4]=peer;
    m[5]=passed; m[6]=cost; m[7]=s->req[pos]; m[8]=s->req[pos+1]; m[9]=s->req[4];
    if (s->post(m,4*(11+k),s->next,4*(3+k),&scratch,0)) return -2;
    s->req[pos]=s->next[0];
    s->req[pos+1]=s->next[1];
    s->req[4]=s->next[2];
    memcpy(m+11,s->next+3,4*k);
    s->req[5]=m[10+k];
    s->pending=10;
    return 0;
}

/* Expose committed local fields for functional checks, excluding the scratch frames. */
int state(const session *s,uint32_t *out,size_t words) {
    if (!s || !s->active || !out || words!=24+s->K/20) return -1;
    out[0]=s->n; out[1]=s->pending; out[2]=s->denials; out[3]=s->req[4];
    for (unsigned j=0;j<10;j++) {
        out[4+j]=s->req[7+3*j];
        out[14+j]=s->req[8+3*j];
    }
    memcpy(out+24,s->msg+11,4*(s->K/20));
    return 0;
}
