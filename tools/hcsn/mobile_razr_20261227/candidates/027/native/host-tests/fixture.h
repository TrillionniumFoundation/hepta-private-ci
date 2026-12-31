#ifndef HEPTA_HTPA_HOST_FIXTURE_H
#define HEPTA_HTPA_HOST_FIXTURE_H
/* TEST ONLY. Never production QNN or hardware evidence. */
enum FixtureMode { FIX_NORMAL, FIX_OPEN_FAIL, FIX_CLOSE_ONCE, FIX_EARLY_DENSE,
 FIX_RETIRE_BLOCK, FIX_DENSE_BLOCK, FIX_DENSE_DELAY, FIX_OPEN_DELAY };
void fixture_mode(enum FixtureMode);
void fixture_wait_retire(void);
void fixture_wait_dense(void);
void fixture_release(void);
unsigned fixture_live(void);
unsigned fixture_dense_calls(void);
unsigned fixture_close_calls(void);
#endif
