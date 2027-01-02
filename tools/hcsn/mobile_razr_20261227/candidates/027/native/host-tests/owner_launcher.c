/* HOST ONLY: drop privileges before executing an approved test binary/JVM.
 * No production UID gate is replaced, and no phone/SDK permission is inferred. */
#define _GNU_SOURCE
#include <grp.h>
#include <stdio.h>
#include <unistd.h>
int main(int argc,char **argv){
 if(argc<2||argv[1][0]!='/'){fputs("absolute executable required\n",stderr);return 64;}
 if(getuid()==0){
  if(setgroups(0,NULL)||setgid(10000)||setuid(10000)){perror("HOST test privilege drop");return 77;}
 }
 if(getuid()<10000||getuid()!=geteuid()){fputs("actual HOST UID >=10000 required; production gate unchanged\n",stderr);return 77;}
 execv(argv[1],argv+1);perror("HOST test exec");return 126;
}
