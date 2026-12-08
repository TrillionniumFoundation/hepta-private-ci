// Keep the original test namespace: two crash tests restart this binary by exact name.
include!("ndu_publication_test_parts/01_owner_and_checkpoint_tests.rs");
include!("ndu_publication_test_parts/02_guarded_cutover_tests.rs");
include!("ndu_publication_test_parts/03_orphan_begin_tests.rs");
include!("ndu_publication_test_parts/04_path_and_history_tests.rs");
include!("ndu_publication_test_parts/05_readback_identity_tests.rs");
include!("ndu_publication_test_parts/06_tail_marker_principal_tests.rs");
include!("ndu_publication_test_parts/07_process_crash_tests.rs");
