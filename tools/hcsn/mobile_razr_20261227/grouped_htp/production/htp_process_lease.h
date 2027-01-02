#ifndef HEPTA_HTP_PROCESS_LEASE_H
#define HEPTA_HTP_PROCESS_LEASE_H
/* Link exactly once in the combined old11/grouped6 JNI artifact. */
int htp_process_lease_take(void *owner);
int htp_process_lease_release(void *owner);
#endif
