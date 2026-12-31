#ifndef HEPTA_LPQ_INTEGRITY_H
#define HEPTA_LPQ_INTEGRITY_H
#include <stddef.h>
#include <stdint.h>
#include <sys/stat.h>
#define LPQ_PATH 4096
typedef struct { uint32_t h[8]; uint64_t bytes; unsigned used; unsigned char block[64]; } LpqSha256;
typedef struct {int fd;struct stat st;char path[LPQ_PATH],sha256[65];} LpqFile;
void lpq_sha_init(LpqSha256 *);
void lpq_sha_update(LpqSha256 *,const void *,size_t);
void lpq_sha_final(LpqSha256 *,char out[65]);
int lpq_hex(const char *,size_t);
uint64_t lpq_clock_ns(void);
void lpq_file_init(LpqFile *);
int lpq_file_open(LpqFile *,const char *,uint64_t,const char *);
int lpq_file_unchanged(const LpqFile *);
void lpq_file_close(LpqFile *);
int lpq_read_at(const LpqFile *,void *,size_t,uint64_t);
#endif
