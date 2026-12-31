#define _GNU_SOURCE
#include "probe_integrity.h"
#include <errno.h>
#include <fcntl.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>
static uint32_t rr(uint32_t x,unsigned n){return (x>>n)|(x<<(32-n));}
static const uint32_t K[64]={
0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2};
static void block(LpqSha256 *s,const unsigned char *p){
 uint32_t w[64];for(unsigned i=0;i<16;i++)w[i]=(uint32_t)p[4*i]<<24|(uint32_t)p[4*i+1]<<16|(uint32_t)p[4*i+2]<<8|p[4*i+3];
 for(unsigned i=16;i<64;i++){uint32_t x=w[i-15],y=w[i-2];w[i]=w[i-16]+(rr(x,7)^rr(x,18)^(x>>3))+w[i-7]+(rr(y,17)^rr(y,19)^(y>>10));}
 uint32_t a=s->h[0],b=s->h[1],c=s->h[2],d=s->h[3],e=s->h[4],f=s->h[5],g=s->h[6],h=s->h[7];
 for(unsigned i=0;i<64;i++){uint32_t t=h+(rr(e,6)^rr(e,11)^rr(e,25))+((e&f)^((~e)&g))+K[i]+w[i];uint32_t u=(rr(a,2)^rr(a,13)^rr(a,22))+((a&b)^(a&c)^(b&c));h=g;g=f;f=e;e=d+t;d=c;c=b;b=a;a=t+u;}
 s->h[0]+=a;s->h[1]+=b;s->h[2]+=c;s->h[3]+=d;s->h[4]+=e;s->h[5]+=f;s->h[6]+=g;s->h[7]+=h;
}
void lpq_sha_init(LpqSha256 *s){memset(s,0,sizeof(*s));const uint32_t h[8]={0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19};memcpy(s->h,h,sizeof(h));}
void lpq_sha_update(LpqSha256 *s,const void *data,size_t n){const unsigned char *p=data;s->bytes+=n;while(n){size_t a=64-s->used;if(a>n)a=n;memcpy(s->block+s->used,p,a);s->used+=(unsigned)a;p+=a;n-=a;if(s->used==64){block(s,s->block);s->used=0;}}}
void lpq_sha_final(LpqSha256 *s,char out[65]){uint64_t bits=s->bytes*8;unsigned char tail[128]={0x80};unsigned n=s->used<56?56-s->used:120-s->used;for(unsigned i=0;i<8;i++)tail[n+i]=(unsigned char)(bits>>(56-8*i));lpq_sha_update(s,tail,n+8);for(unsigned i=0;i<8;i++)snprintf(out+i*8,9,"%08x",s->h[i]);out[64]=0;}
int lpq_hex(const char *s,size_t n){if(!s||strnlen(s,n+1)!=n)return 0;for(size_t i=0;i<n;i++)if(!((s[i]>='0'&&s[i]<='9')||(s[i]>='a'&&s[i]<='f')))return 0;return 1;}
uint64_t lpq_clock_ns(void){struct timespec t;if(clock_gettime(CLOCK_BOOTTIME,&t)||t.tv_sec<0)return 0;return (uint64_t)t.tv_sec*UINT64_C(1000000000)+(uint64_t)t.tv_nsec;}
void lpq_file_init(LpqFile *f){memset(f,0,sizeof(*f));f->fd=-1;}
static int same(const struct stat *a,const struct stat *b){return a->st_dev==b->st_dev&&a->st_ino==b->st_ino&&a->st_size==b->st_size&&a->st_mode==b->st_mode&&a->st_uid==b->st_uid&&a->st_gid==b->st_gid&&a->st_nlink==b->st_nlink&&a->st_mtim.tv_sec==b->st_mtim.tv_sec&&a->st_mtim.tv_nsec==b->st_mtim.tv_nsec&&a->st_ctim.tv_sec==b->st_ctim.tv_sec&&a->st_ctim.tv_nsec==b->st_ctim.tv_nsec;}
int lpq_file_unchanged(const LpqFile *f){struct stat a,b;return f&&f->fd>=0&&!fstat(f->fd,&a)&&!lstat(f->path,&b)&&same(&f->st,&a)&&same(&a,&b);}
void lpq_file_close(LpqFile *f){if(f&&f->fd>=0){close(f->fd);f->fd=-1;}}
int lpq_read_at(const LpqFile *f,void *p,size_t n,uint64_t off){if(!f||f->fd<0||off>(uint64_t)f->st.st_size||n>(uint64_t)f->st.st_size-off)return 0;size_t done=0;while(done<n){ssize_t r=pread(f->fd,(char *)p+done,n-done,(off_t)(off+done));if(r<0&&errno==EINTR)continue;if(r<=0)return 0;done+=(size_t)r;}return 1;}
int lpq_file_open(LpqFile *f,const char *path,uint64_t bytes,const char *hash){
 if(!f||f->fd!=-1||!path||path[0]!='/'||strlen(path)>=LPQ_PATH||!lpq_hex(hash,64))return 0;
 char canonical[LPQ_PATH];if(!realpath(path,canonical)||strcmp(path,canonical))return 0;
 f->fd=open(path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW);if(f->fd<0)return 0;
 if(fstat(f->fd,&f->st)||!S_ISREG(f->st.st_mode)||f->st.st_nlink!=1||(f->st.st_mode&0022)||f->st.st_size<0||f->st.st_size>INT64_C(1073741824)||(bytes&&(uint64_t)f->st.st_size!=bytes)){lpq_file_close(f);return 0;}
 memcpy(f->path,path,strlen(path)+1);LpqSha256 s;lpq_sha_init(&s);unsigned char buf[65536];
 uint64_t off=0;while(off<(uint64_t)f->st.st_size){size_t n=(uint64_t)f->st.st_size-off;if(n>sizeof(buf))n=sizeof(buf);if(!lpq_read_at(f,buf,n,off)){lpq_file_close(f);return 0;}lpq_sha_update(&s,buf,n);off+=n;}
 lpq_sha_final(&s,f->sha256);if(strcmp(hash,f->sha256)||!lpq_file_unchanged(f)){lpq_file_close(f);return 0;}return 1;
}
