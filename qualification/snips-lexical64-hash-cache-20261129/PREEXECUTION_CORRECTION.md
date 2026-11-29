# Pre-execution test-selector correction

The original source freeze is commit d0dfc121280a1ba8a0ca693e88c4fda1864728a6, harness SHA256 1a9535188264cb52cff278eb8d560171446a3f5a1605c6125cd1ca14022db46c. No formal cost case or real-corpus/model execution occurred before this correction.

The first synthetic invocation completed at 2026-11-29T16:39:23.336869+00:00 and reported six passing cases. Its preserved log SHA256 is acfaabc126c51470dbabc5a4a564771262c7e96be1a589092eedc267f3a8ef68, 1,206 bytes. The result must be classified as **four intended cache semantic cases and two unintended old baseline claim cases**, not six intended new-harness checks.

The first module inserted the old baseline directory at the front of sys.path in order to import the unchanged original features(). The second requested module name, test_case_claim, also existed in that baseline directory. unittest therefore imported the old module. The actual log identifies the old CaseClaimTests class and old test function names, which exposed the error before formal measurements.

The original log, receipt, claim and authorization record remain under results/validation and results/EXECUTION_AUTHORIZATION.json. Their successful exit remains a fact; its coverage claim is restricted to the cases actually loaded.

The correction renames only the new claim fixture module to test_cache_claim_runner.py, retaining its file bytes unchanged. The earlier 17 source files and all encoder/model/runner/analyzer algorithms, data, thresholds, memory parameters and the 84-case schedule remain unchanged.

The new run_synthetic_checks.py is an explicit invocation/selection wrapper. Before running any test, it prints and validates the actual sys.modules __file__ paths for both test modules, the candidate encoder, the new runner and the original feature module. It rejects any import of the old test_case_claim or run_experiment modules. It loads six fully qualified case names and verifies that exact list before calling the test runner. HARNESS_README.md names this explicit selector.

This is a correction to pre-execution test selection, not a second candidate, tuning attempt or repeated performance sample. The next invocation is separately claimed and logged. It may run only after the corrected source manifest and remote commit are frozen and reviewed.
