#define _GNU_SOURCE
#include <sys/wait.h>
#include <sys/prctl.h>
#define main original_fixed_entry_never_called
#include "../build-r2/calculator030_owner.c"
#undef main
int main(int argc,char **argv){
 if(argc!=2)return 64;
 if(!strcmp(argv[1],"stat")){unsigned char b[8194];size_t n=readfd(0,b,8192);uint64_t start;pid_t parent;procstat(b,n,&start,&parent);printf("parsed_original_start=%llu parent=%d\n",(unsigned long long)start,parent);return 0;}
 if(strcmp(argv[1],"own-child-pidfd"))return 64;
 pid_t child=fork();if(child<0)return 65;
 if(!child){prctl(PR_SET_PDEATHSIG,SIGKILL);if(getppid()==1)_exit(0);for(;;)pause();}
 int pfd=(int)syscall(SYS_pidfd_open,child,0);if(pfd<0)return 66;
 until=now_ms()+2500;begun=now_ms();
 if(dead(pfd,0))return 67;
 if(syscall(SYS_pidfd_send_signal,pfd,SIGKILL,NULL,0))return 68;
 if(!dead(pfd,2000))return 69;
 int status;if(waitpid(child,&status,0)!=child||!WIFSIGNALED(status)||WTERMSIG(status)!=SIGKILL)return 70;
 errno=0;if(syscall(SYS_pidfd_send_signal,pfd,SIGKILL,NULL,0)!=-1||errno!=ESRCH)return 71;
 close(pfd);puts("{\"domain\":\"HOST_only_fixture\",\"original_phone_entry_called\":false,\"held_child_pidfd_exit\":true,\"retained_handle_esrch\":true}");return 0;
}
