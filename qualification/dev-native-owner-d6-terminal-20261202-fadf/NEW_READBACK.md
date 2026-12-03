# New independent D6 artifact readback

This four-file appendix follows the original thirteen-file container proposal 9df5edffbd8fa639a263681350c48f0c582860a4. Those thirteen files remain unchanged. Their READBACK_STATUS.json.gz describes the historical custody state before this new execution.

The previous local output file was not retrieved. A separately authorized, new independent execution of the exact original reader 267e66c71719b39c8883ee41ad3a9f3e33da65ba used the already preserved original ZIP, full job log, two original API records, static source expectations, and complete original Git response. It performed no artifact download, native test, model call, Memory write, or archived-source execution.

The new reader started at 2026-12-02T01:21:06.865377+00:00 and completed at 2026-12-02T01:21:06.999878+00:00. Its child exit code was 0. The independently retained host job 1a234574e26-50d7-fbc also completed successfully. NEW_EXECUTION.json.gz preserves the actual arguments, input byte identities, time, stdout and stderr; NEW_PROCESS_CUSTODY.json.gz preserves the wrapper source, original process start/status/read responses and verified transfer metadata.

NEW_READBACK.json.gz decodes to 21,685 bytes with SHA-256 9e61c6e0bd3c22c573441e621830e4812e6cbdeeeb7d117646dc14c0b121b7cd and Git blob db4fbee59a5da4799217c94d1ae1230aba9efcfb. These bytes exactly match the identity recorded before the outage. They are preserved as the result of this new execution, not as a claim that the old local file was recovered.

The complete verification again checked 631 manifest files, 596 raw source files against the complete nontruncated 12,788-entry Git tree, 118 source pins, all inventory/JUnit identities, 35 required results, 19 ignored identities and 51 frozen executable identities. D6 remains **1,284 ordinary cases passed, one failed, and 19 ignored**. The complete core package passed 55 cases and retained one original ignored case. All four privileged parents, just fix, and final just fmt were not reached. The native qualification result remains false.

## Appendix byte identities

The original CONTAINERS.json describes the earlier thirteen-file package. The additional three containers have these exact identities:

- NEW_READBACK.json.gz: encoded 5340 bytes, SHA-256 cde7891f113eccf776f163644391a272aa8fff76da470beb6a0e1df830426d50, Git blob f9b4d5d9d4e3bedf839b7da1bace1e5d070eff88; decoded 21685 bytes, SHA-256 9e61c6e0bd3c22c573441e621830e4812e6cbdeeeb7d117646dc14c0b121b7cd, Git blob db4fbee59a5da4799217c94d1ae1230aba9efcfb.
- NEW_EXECUTION.json.gz: encoded 1748 bytes, SHA-256 c213e21fafb76f7826cb108cb46c4ed7bfabf3d23c38de61ffb9f9fcb091ec0c, Git blob b415dd2bdb2511173a29fbb552cc028aa99d94ea; decoded 4317 bytes, SHA-256 bee3ae2faeb0027842b4493f27c0f07ec48e65912e6b3d37d874c6c4d7921ec2, Git blob 9b8417db31b7bd047cfa03b4b38f8e577b5b2f85.
- NEW_PROCESS_CUSTODY.json.gz: encoded 7021 bytes, SHA-256 6387c118cf0e99c3b4cfc040d64bd4b37257a8a1a238280c5c59b05711c8ac8a, Git blob 56ca212c185c3fc369687100e97b4237775844a1; decoded 26908 bytes, SHA-256 50bba0520b23aa6042ff0ac8bfdd53d9971b63cc84c916dc8568e6d5f5e9ff08, Git blob 96281df5d696d5d17468a03e80e7991e1799fcc0.

This appendix preparation only checks standard gzip roundtrips and formats this new document with the existing Prettier 3.5.3. It does not execute the artifact reader again. The owning audit's project gates are separate. No blob-size exception is added.
