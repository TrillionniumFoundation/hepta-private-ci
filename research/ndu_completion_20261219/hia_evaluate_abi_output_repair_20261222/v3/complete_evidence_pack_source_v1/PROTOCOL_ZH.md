# V3 完整原始证据字节打包（SOURCE ONLY）
1. 固定原根 /home/qian-qi/.cache/ndu-hia-evaluate-abi-output-repair-282018167c22-v3；实际 materialization_v1 42件、qualification_run_v2 6件，共48件3035794B。INPUT_BINDINGS 给出每件实际 file_info 完整SHA、大小；不重新计算31方法、Core、Native、HIA或Git。
2. 父实际 H 为 materializer 1a2a68921d1-d253-188c0、31资格 1a2a68b14d1-d253-188f4。原 RESULT、两完整 tree manifests、9个原 command 的 argv/stdin/全部存在的 stdout/stderr/收尾 receipt 均保持原字节。Root另发表原H权威公开投影，本打包不会制造H终态。
3. full_tree.stdout.bin 483510B/f2d579e57b7368edfb6001d9c405a2674756e3d1f2c76ace052143a883363297 与 blob_sizes.stdout.bin 218433B/b54e4b182c7dae93303ae7581511b9f39a6e118fe97a37c50f1bf02c28228e0c 完整归档，不截断、转写或重生。
4. complete_blobs 的原 stdout 为直接物化sink：原 receipt 观测131313213B/SHA5af2451b1bc457764afb56e5b984d5574c41a8d6b99916d329a11b9d7688023c，retained stdout=0且物化为源码；原计划从未创建同名stdout.bin。不得伪造重复流或把不存在文件说成后来丢失。
5. 新输出 package_v1 必须尚不存在。每原文件 canonical/单链接/普通/长度/SHA/首末相同；两 commands 目录实际集合须精确匹配39＋5文件。输入总额固定3035794B，单件≤2MiB。
6. 标准库 USTAR＋xz preset6，mtime/uid/gid固定0、mode0600、文件排序固定；读回48普通tar members逐件完整SHA。无提取到源目录、无数组解码或模型导入。
7. 完整压缩原件只保留ROG；Git发表PARTS.json规定的顺序96KiB原字节分片，每片重新读回，整串长度/SHA等于archive。完整ARCHIVE_MANIFEST保留全部48原件身份；两个RESULT另给原字节小副本。
8. 原objects.git与131MB checkout不在这个48件证据集合，未删除/重写；PARENT/PATCHED完整manifest在archive中。原H私有transport/env/capability原文不选入本包，Root公开投影独立处理。
9. 唯一请求90s/256MiB/CPU100，内部60s，archive≤8MiB；只字节读/压缩/写，不启动子进程。第一错误保留，partial不覆盖、不自动重跑。BYTE_RESULT早期passed仍需原打包H0/双EOF与最终文件收尾共同判定；它仅证明打包完整。
10. 发布SOURCE组含pack_evidence.py、INPUT_BINDINGS、PACK_BINDINGS、REQUEST、此协议和SOURCE_MANIFEST，总行数<500。实际RESULT发表组用PUBLIC_MANIFEST列出的分片及小文件，不加入完整archive、不需要新增大blob例外。
