# CI 原始通道结果

固定运行 52981120701，PR #8906，source d2ab3bfd541bb2c07c84a686a71428ed0ec1c7dc。以下日志是 GitHub 原字节（包括 UTF-8 BOM），两份 Git blob 身份独立一致。

- SOURCE_HEAD_164043213688.log：实际源码通道成功；固定 tree 3adf14c004af073236c1b0367c9b7874411e9c79。原生前置、锁检查、受选边界测试与源码不变门执行并通过。多段测试 summary 属于不同过滤器/重复 harness，不相加宣称唯一测试总数。
- BASE_MERGE_164043214261.log：测试前身份检查失败；原 event base a1828050c3f4b58e7bb946f6dda73c35575ad3e3 与读取时实时合并对象 base eec777cfa6d679a6033ea17908434021160e4180 不同。没有执行该合并树的测试，不能将它说成源码测试退化。

Architecture required 因此仍失败；独立 blocking run 52981120605 最近读取仍 queued。canary 成功展开后只执行 metadata，两项 native build skipped。旧运行不重写，不放宽身份门；后继不可变事件身份审查另立记录。
