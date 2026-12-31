# Compact codec V1：唯一有界合成资格计划

## 执行与范围

在冻结全部新源码和四个原 ledger 执行依赖后，由 `run_qualification_v1.py --freeze-sha256 <frozen SHA>` 启动一次 `test_compact_codec_v1.py`。
输出目录固定 `qualification_v1/` 且必须不存在；所有文件排他创建，不覆盖，不自动重试。
当前准备工作未打开实际私有消息或 NPZ。资格只生成小合成 Context、Fraction、Addition、Removal 和本地文件。

资源上限：1 CPU、1 thread、nice 至少 15、每进程 512 MiB address space、45 秒 CPU、60 秒进程组 wall、单文件 8 MiB。
内部五次 CLI 按顺序运行，各自 10 秒 timeout，并继承资源限制。
外层记录整个 child tree 的 CPU/wall 和 waited-process peak RSS，以及 operator 自身时间；内部 API/CLI 时间为嵌套明细，不再次相加。
任何超时或异常停止并保留当前记录，不悄悄将新执行放进同一身份。

## 14 个命名资格项

1. 四个固定域的 exact roundtrip：正域、跨负域、正单点、负单点；包括 tie-only、零线与非 dyadic Fraction。
2. seed 629731 的八个小矩阵：独立手写 LEB128/wire oracle；原始逐线 direct max 在全部 pairwise intersections、域端点和相邻中点核对。
3. 大分母、一般非 dyadic Fraction 的精确来回。
4. 八条固定短消息序列：重发、反序、先撤销后迟到加入、永久 tombstone，撤销强批次后恢复另一批次的隐藏包络。
5. 相同 canonical visible、不同原始 raw digest 的同 tag 冲突；另测不同 payload 冲突，保留旧 state。
6. 对一个固定 tiny packet 的每个真前缀逐一拒绝；全包仍成功。
7. magic/version/kind、尾随数据、可变 carrier、域/row/budget context 变化拒绝。
8. 非最短 varint、零分母、未约分、非规范零、integer bit/byte cap 拒绝。
9. 固定列数、空列和活动线数超 cap 拒绝。
10. 乱序、重复、隐藏、tie-only 线及 singleton 的非零斜率表示拒绝。
11. 编码器拒绝非法原消息：raw digest、tag、origin、非 Fraction segment、未知类型。
12. 第二列晚期解码失败时第一列已完成的工作仍记录，旧 state 不改变且 apply 未启动。
13. 整包 byte cap、work cap 和 trace 重用拒绝，旧 trace 不覆盖。
14. 五次真实本地 CLI：encode、decode、坏 packet、重复 JSON key、已有输出拒绝覆盖。

## 计数与原始证据

公开 `COUNTS` 分别记录顶层 codec API attempted/completed、预期 API 拒绝、原 ledger prepare attempted/completed、基准 empty/apply attempted/completed、真实 CLI 启动/终态/成功/拒绝。
`apply_packet` 内嵌 decode 和原 apply 的工作保留在子 trace；它们不会再次算作测试驱动直接发出的 codec API 调用。
前缀数、direct-max 点数、实际 wire/JSON/context 字节由唯一执行记录产生，不在执行前冒报。
本地 CLI 将转换前后字节 SHA、source 前后 SHA、输入读取、解码重建工作、失败信息与成本保存到各自 receipt。

消息大小表分别列 binary packet、原 canonical JSON message 和单份共享 Context bootstrap；不会只列省去 Context 后的字节而隐藏首次上下文成本。
源/结果/进程记录及所有 tiny fixture 保留；本轮没有任何 actual 私有消息、NPZ、模型 forward、候选构造、优化或网络实验。

## 接受边界

数学论证依赖同一已绑定完整 Context，digest 比较不代替身份认证。
此资格只证明所列有限合成输入的一致性与拒绝行为，配合显式可逆性证明使用；不声称穷尽所有字节串。
原 ledger 的 state/history/work/payload cap 全部保留，codec 成功不保证无限历史或所有消息顺序永远可接收。
实际已存消息的压缩字节及重建成本，需主代理复核后另作独立只读实例。
