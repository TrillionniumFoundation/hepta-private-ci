# Independent audit publication scope

The original independent audit is retained unchanged in the complete evidence archive. The public JSON replaces only the workspace root prefix with the literal `$WORK/`; numerical conclusions, relative filenames and hashes are unchanged.

Core audit replacements: 44; plot audit replacements: 23. The original core audit SHA-256 is `feda0a1cbb7c0321c00932c6706bb2d3a17215eff43e29fac4318b2f09e78108` and the original plot audit SHA-256 is `b74d517c06c99d3586a1a6272bc11aefff5d6650fd073bcd13aefefe106d7839`. The complete private audit manifest is `4cc3ed71d3738027f25f7a94f6cffeced33875c49702e53cd6d9fbd8d94c94dc`.

The core run performed 6,315,815 checks without model inference, target rescoring, or reading/hashing raw target files. Plot checks use already saved validation scores. Check counts are not independent sample counts. See INDEPENDENT_REVIEW_ZH.md for all negative results and role boundaries.
