#include "htp_process_lease.h"
#include <pthread.h>
static pthread_mutex_t lock=PTHREAD_MUTEX_INITIALIZER;
static void *current_owner;
int htp_process_lease_take(void *owner){
 if(!owner)return 0;
 pthread_mutex_lock(&lock);int ok=current_owner==0;
 if(ok)current_owner=owner;
 pthread_mutex_unlock(&lock);return ok;
}
int htp_process_lease_release(void *owner){
 if(!owner)return 0;
 pthread_mutex_lock(&lock);int ok=current_owner==owner;
 if(ok)current_owner=0;
 pthread_mutex_unlock(&lock);return ok;
}
