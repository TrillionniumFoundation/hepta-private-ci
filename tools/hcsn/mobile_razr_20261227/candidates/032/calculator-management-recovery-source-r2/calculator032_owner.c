#define _GNU_SOURCE
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>
#include "original032.h"
#ifndef RENAME_NOREPLACE
#define RENAME_NOREPLACE 1
#endif
/* Fixed original broker. Signal delivery or pidfd exit is not VD release. */
static int attempted,delivered,observed,phase,rootfd=-1;
static uint64_t begun,until;
static const char *nonce,*proof;
static uint64_t now_ms(void){struct timespec t;if(clock_gettime(CLOCK_BOOTTIME,&t))return 0;return (uint64_t)t.tv_sec*1000+(uint64_t)t.tv_nsec/1000000;}
static void fail(const char *why){int e=errno;printf("{\"schema\":\"hepta.calculator032.retained-owner-native.v1\",\"passed\":false,\"phase\":%d,\"error\":\"%s\",\"errno\":%d,\"signal_attempted\":%s,\"signal_delivered\":%s,\"pidfd_exit_observed\":%s,\"cleanup_known\":false}\n",phase,why,e,attempted?"true":"false",delivered?"true":"false",observed?"true":"false");fflush(stdout);exit(70);}
static void need(int ok,const char *why){if(!ok)fail(why);}
static int hex(const char *s,size_t n){if(strlen(s)!=n)return 0;for(size_t i=0;i<n;i++)if(!((s[i]>='0'&&s[i]<='9')||(s[i]>='a'&&s[i]<='f')))return 0;return 1;}
static uint64_t number(const char *s){need(*s&&strlen(s)<20,"number");uint64_t x=0;for(;*s;s++){need(*s>='0'&&*s<='9',"number");x=x*10+(unsigned)(*s-'0');}return x;}
static size_t readfd(int fd,unsigned char *b,size_t max){size_t n=0;while(n<=max){ssize_t r=read(fd,b+n,max+1-n);if(r<0&&errno==EINTR)continue;need(r>=0,"read_failed");if(!r)return n;n+=(size_t)r;}fail("read_bound");return 0;}
static size_t readat(int d,const char *s,unsigned char *b,size_t max){int f=openat(d,s,O_RDONLY|O_CLOEXEC|O_NOFOLLOW);need(f>=0,"open_read");size_t n=readfd(f,b,max);need(close(f)==0,"close_read");return n;}
static void writeall(int fd,const char *p,size_t n){while(n){ssize_t r=write(fd,p,n);if(r<0&&errno==EINTR)continue;need(r>0,"write_failed");p+=r;n-=r;}}
static void putnew(int d,const char *name,const char *s,uid_t uid){int f=openat(d,name,O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC|O_NOFOLLOW,0600);need(f>=0,"once_or_record_exists");need(fchown(f,uid,uid)==0,"record_owner");writeall(f,s,strlen(s));need(fsync(f)==0&&close(f)==0&&fsync(d)==0,"durability");}
static void budget(void){unsigned char b[96];int f=open("/proc/sys/kernel/random/boot_id",O_RDONLY|O_CLOEXEC|O_NOFOLLOW);need(f>=0,"boot_open");size_t n=readfd(f,b,95);close(f);need(n==sizeof(ORIGINAL_BOOT)-1&&!memcmp(b,ORIGINAL_BOOT,n),"same_original_boot");uint64_t t=now_ms();need(t>ORIGINAL_EXPIRES&&t>=begun&&t<until&&until-t<=5000,"expired_lease_and_fixed_emergency_budget");}
static void procstat(const unsigned char *raw,size_t n,uint64_t *start,pid_t *parent){char text[8194];need(n>0&&n<sizeof(text),"stat_bound");memcpy(text,raw,n);text[n]=0;char prefix[64];snprintf(prefix,sizeof(prefix),"%d (",ORIGINAL_PID);need(!strncmp(text,prefix,strlen(prefix)),"stat_pid");char *end=strrchr(text,')');need(end&&end[1]==' ',"stat_format");char *save=NULL,*v=strtok_r(end+2," \n",&save);int field=0;*start=0;*parent=0;while(v){if(field==0)need(strlen(v)==1&&strchr("RSDTtKWIP",*v),"live_original");if(field==1)*parent=(pid_t)number(v);if(field==19)*start=number(v);v=strtok_r(NULL," \n",&save);field++;}need(field>=22&&*parent==ORIGINAL_PPID&&*start==ORIGINAL_START,"original_parent_start");}
static void process(int pd){struct stat st;need(fstat(pd,&st)==0&&S_ISDIR(st.st_mode)&&st.st_uid==0&&(uint64_t)st.st_dev==ORIGINAL_PROC_DEV&&(uint64_t)st.st_ino==ORIGINAL_PROC_INO,"held_original_proc");unsigned char a[8194],b[65538],z[8194],status[16386];uint64_t s1,s2;pid_t p1,p2;size_t n=readat(pd,"stat",a,8192);procstat(a,n,&s1,&p1);n=readat(pd,"cmdline",b,65536);need(n==sizeof(ORIGINAL_ARGV)&&!memcmp(b,ORIGINAL_ARGV,n),"full_original_nul_argv");n=readat(pd,"status",status,16384);status[n]=0;char *u=strstr((char*)status,"\nUid:");unsigned long v1,v2,v3,v4;need(u&&sscanf(u,"\nUid:\t%lu\t%lu\t%lu\t%lu",&v1,&v2,&v3,&v4)==4&&!(v1|v2|v3|v4),"all_root_uids");n=readat(pd,"stat",z,8192);procstat(z,n,&s2,&p2);need(s1==s2&&p1==p2,"stable_original_proc");}
static int dead(int fd,int timeout){struct pollfd p={.fd=fd,.events=POLLIN};uint64_t end=now_ms()+(unsigned)timeout;if(end>until)end=until;int r;do{uint64_t t=now_ms();r=poll(&p,1,t<end?(int)(end-t):0);}while(r<0&&errno==EINTR&&now_ms()<end);need(r>=0&&!(p.revents&(POLLNVAL|POLLERR)),"pidfd_poll");return r>0&&(p.revents&(POLLIN|POLLHUP));}
static void signal_one(void){
 phase=1;int pf=(int)syscall(SYS_pidfd_open,ORIGINAL_PID,0);need(pf>=0,"pidfd_required_no_numeric_fallback");
 char path[64];snprintf(path,sizeof(path),"/proc/%d",ORIGINAL_PID);int pd=open(path,O_RDONLY|O_DIRECTORY|O_CLOEXEC|O_NOFOLLOW);need(pd>=0,"original_proc_open");need(!dead(pf,0),"already_exited");process(pd);budget();
 char s[2048];int n=snprintf(s,sizeof(s),"{\"schema\":\"hepta.calculator032.retained-owner-native.intent.v1\",\"nonce\":\"%s\",\"task_id\":\"%s\",\"generation\":\"%s\",\"pid\":%d,\"uid\":0,\"ppid\":%d,\"start_ticks\":%llu,\"signal\":9,\"original_expires_elapsed_ms\":%llu,\"started_elapsed_ms\":%llu,\"deadline_elapsed_ms\":%llu,\"numeric_pid_signal\":false,\"automatic_retry\":false}\n",nonce,ORIGINAL_TASK,ORIGINAL_GENERATION,ORIGINAL_PID,ORIGINAL_PPID,(unsigned long long)ORIGINAL_START,(unsigned long long)ORIGINAL_EXPIRES,(unsigned long long)begun,(unsigned long long)until);need(n>0&&(size_t)n<sizeof(s),"intent_bound");putnew(rootfd,"signal.intent.json",s,0);
 process(pd);budget();need(!dead(pf,0)&&now_ms()-begun<=1500,"final_original_identity_1500ms");
 attempted=1;errno=0;int r=(int)syscall(SYS_pidfd_send_signal,pf,SIGKILL,NULL,0);int e=errno;delivered=r==0;need(r==0||(r==-1&&e==ESRCH),"held_pidfd_signal");
 uint64_t t=now_ms();need(t<until,"exit_budget");int left=(int)(until-t);if(left>2000)left=2000;observed=dead(pf,left);need(observed,"pidfd_exit_unobserved");close(pd);close(pf);
 n=snprintf(s,sizeof(s),"{\"schema\":\"hepta.calculator032.retained-owner-native.v1\",\"passed\":true,\"phase\":1,\"nonce\":\"%s\",\"pid\":%d,\"start_ticks\":%llu,\"signal_attempted\":true,\"signal_delivered\":%s,\"signal_errno\":%d,\"pidfd_exit_observed\":true,\"pidfd_used\":true,\"numeric_pid_signal\":false,\"group_signal\":false,\"wrapper_signals\":0,\"cleanup_known\":false,\"started_elapsed_ms\":%llu,\"finished_elapsed_ms\":%llu,\"deadline_elapsed_ms\":%llu}\n",nonce,ORIGINAL_PID,(unsigned long long)ORIGINAL_START,delivered?"true":"false",e,(unsigned long long)begun,(unsigned long long)now_ms(),(unsigned long long)until);need(n>0&&(size_t)n<sizeof(s),"receipt_bound");putnew(rootfd,"signal.receipt.json",s,0);fputs(s,stdout);need(fflush(stdout)==0,"stdout_flush");
}
static int has(const unsigned char *b,size_t n,const char *s){size_t m=strlen(s);if(n<m)return 0;for(size_t i=0;i<=n-m;i++)if(!memcmp(b+i,s,m))return 1;return 0;}
static void absent_chain(void){
 DIR *d=opendir("/proc");need(d!=NULL,"proc_inventory");struct dirent *e;size_t seen=0;
 for(;;){errno=0;e=readdir(d);if(!e){need(errno==0,"complete_proc_inventory_eof");break;}if(!*e->d_name||strspn(e->d_name,"0123456789")!=strlen(e->d_name))continue;need(++seen<=65536,"proc_inventory_bound");unsigned long p=strtoul(e->d_name,NULL,10);need(p!=16335&&p!=16343&&p!=16344,"original_chain_still_visible");
 int pd=openat(dirfd(d),e->d_name,O_RDONLY|O_DIRECTORY|O_CLOEXEC|O_NOFOLLOW);if(pd<0&&errno==ENOENT)continue;need(pd>=0,"proc_inventory_open");int f=openat(pd,"cmdline",O_RDONLY|O_CLOEXEC|O_NOFOLLOW);close(pd);if(f<0&&errno==ENOENT)continue;need(f>=0,"proc_inventory_cmdline");unsigned char b[65538];size_t n=readfd(f,b,65536);close(f);need(!has(b,n,ORIGINAL_GENERATION)&&!has(b,n,ORIGINAL_TASK),"original_generation_visible");}
 need(closedir(d)==0,"proc_inventory_close");budget();
}
static void journal(int fd){struct stat s;need(fstat(fd,&s)==0&&S_ISREG(s.st_mode)&&s.st_uid==10481&&s.st_nlink==1&&(s.st_mode&0777)==0600&&s.st_size==(off_t)sizeof(ORIGINAL_JOURNAL)&&(uint64_t)s.st_dev==ORIGINAL_JOURNAL_DEV&&(uint64_t)s.st_ino==ORIGINAL_JOURNAL_INO,"original_journal_inode");unsigned char b[sizeof(ORIGINAL_JOURNAL)+2];need(lseek(fd,0,SEEK_SET)==0,"journal_seek");size_t n=readfd(fd,b,sizeof(ORIGINAL_JOURNAL));need(n==sizeof(ORIGINAL_JOURNAL)&&!memcmp(b,ORIGINAL_JOURNAL,n),"original_journal_bytes");}
static void archive_one(void){
 phase=2;need(proof&&hex(proof,64),"complete_host_proof_hash");absent_chain();
 int files=open("/data/user/0/org.trillionnium.hepta.local/files",O_RDONLY|O_DIRECTORY|O_CLOEXEC|O_NOFOLLOW);struct stat fs;need(files>=0&&fstat(files,&fs)==0&&fs.st_uid==10481&&S_ISDIR(fs.st_mode),"app_files");
 int tasks=openat(files,"explicit-readonly-v2",O_RDONLY|O_DIRECTORY|O_CLOEXEC|O_NOFOLLOW);need(tasks>=0,"tasks_root");struct stat ts;need(fstat(tasks,&ts)==0&&ts.st_uid==10481&&S_ISDIR(ts.st_mode)&&ts.st_dev==fs.st_dev,"tasks_identity");
 int task=openat(tasks,ORIGINAL_TASK,O_RDONLY|O_DIRECTORY|O_CLOEXEC|O_NOFOLLOW);close(tasks);need(task>=0&&fstat(task,&ts)==0&&ts.st_uid==10481&&S_ISDIR(ts.st_mode)&&ts.st_dev==fs.st_dev,"original_task");
 const char *active="explicit-readonly.active.v2.json",*saved="emergency-original-active-journal.r1.json";int old=openat(files,active,O_RDONLY|O_CLOEXEC|O_NOFOLLOW);need(old>=0,"active_journal");journal(old);
 struct stat st;need(fstatat(task,saved,&st,AT_SYMLINK_NOFOLLOW)<0&&errno==ENOENT,"archive_must_be_new");
 char s[2048];int n=snprintf(s,sizeof(s),"{\"schema\":\"hepta.calculator032.emergency-journal-archive.intent.v1\",\"nonce\":\"%s\",\"task_id\":\"%s\",\"generation\":\"%s\",\"complete_host_release_proof_sha256\":\"%s\",\"original_journal_sha256\":\"%s\",\"old_failures_rewritten\":false,\"npu_latch_touched\":false}\n",nonce,ORIGINAL_TASK,ORIGINAL_GENERATION,proof,ORIGINAL_JOURNAL_SHA);need(n>0&&(size_t)n<sizeof(s),"archive_intent_bound");putnew(task,"emergency-archive.intent.r1.json",s,10481);
 absent_chain();journal(old);need(fstatat(files,active,&st,AT_SYMLINK_NOFOLLOW)==0&&(uint64_t)st.st_dev==ORIGINAL_JOURNAL_DEV&&(uint64_t)st.st_ino==ORIGINAL_JOURNAL_INO,"last_active_path_identity");budget();
 need(syscall(SYS_renameat2,files,active,task,saved,RENAME_NOREPLACE)==0,"atomic_noreplace_archive");need(fsync(task)==0&&fsync(files)==0,"archive_directory_durability");
 int moved=openat(task,saved,O_RDONLY|O_CLOEXEC|O_NOFOLLOW);need(moved>=0,"archive_readback");journal(moved);journal(old);need(fstatat(files,active,&st,AT_SYMLINK_NOFOLLOW)<0&&errno==ENOENT,"active_absent");
 n=snprintf(s,sizeof(s),"{\"schema\":\"hepta.calculator032.retained-owner-native.v1\",\"passed\":true,\"phase\":2,\"nonce\":\"%s\",\"host_release_proof_sha256\":\"%s\",\"original_journal_sha256\":\"%s\",\"atomic_archive\":true,\"original_inode_preserved\":true,\"active_absent\":true,\"old_failures_rewritten\":false,\"npu_latch_touched\":false,\"cleanup_known\":false,\"finished_elapsed_ms\":%llu}\n",nonce,proof,ORIGINAL_JOURNAL_SHA,(unsigned long long)now_ms());need(n>0&&(size_t)n<sizeof(s),"archive_receipt_bound");putnew(task,"emergency-archive.receipt.r1.json",s,10481);
 close(moved);close(old);close(task);close(files);fputs(s,stdout);need(fflush(stdout)==0,"stdout_flush");
}
int main(int argc,char **argv){
 need(argc==4||argc==5,"exact_arguments");need(getuid()==0&&geteuid()==0,"root_only");nonce=argv[2];need(hex(nonce,32),"nonce");until=number(argv[3]);begun=now_ms();need(begun>0,"clock");budget();
 char exe[4096];ssize_t n=readlink("/proc/self/exe",exe,sizeof(exe)-1);need(n>0&&(size_t)n<sizeof(exe),"executable");exe[n]=0;need(!strcmp(exe,ORIGINAL_HELPER_PATH),"fixed_executable_path");
 rootfd=open(ORIGINAL_HELPER_ROOT,O_RDONLY|O_DIRECTORY|O_CLOEXEC|O_NOFOLLOW);struct stat st;need(rootfd>=0&&fstat(rootfd,&st)==0&&S_ISDIR(st.st_mode)&&st.st_uid==0&&(st.st_mode&0777)==0700,"private_fixed_directory");
 if(argc==4&&!strcmp(argv[1],"--signal-original-broker-once"))signal_one();
 else if(argc==5&&!strcmp(argv[1],"--archive-original-journal-once")){proof=argv[4];archive_one();}
 else fail("no_other_operation");close(rootfd);return 0;
}
