/* HOST TEST ONLY: changes no kernel credentials and never belongs in production.
 * Link --wrap=getuid,--wrap=geteuid only in explicitly selected synthetic HOST test artifacts.
 * PID, TID, clocks, threads and the production registry remain real.
 */
#include <stdio.h>
#include <sys/types.h>
#include <unistd.h>
extern uid_t __real_getuid(void);
extern uid_t __real_geteuid(void);
uid_t __wrap_getuid(void) { return (uid_t)10000; }
uid_t __wrap_geteuid(void) { return (uid_t)10000; }
static void __attribute__((constructor)) report_host_uid_fixture(void) {
 fprintf(stderr, "HOST_TEST_ONLY_GETUID_FIXTURE actual_ruid=%lu actual_euid=%lu returned_uid=10000\n",
         (unsigned long)__real_getuid(), (unsigned long)__real_geteuid());
}
