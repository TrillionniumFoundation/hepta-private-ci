# HIA 联合读出 qualifier003：首次实际有限资格与原件验收

## 结论

固定 qualifier003 在 x230 的唯一科学进程 `1a2cfb928ab-17916-3dc` 已权威终态成功：exit 0，stdout/stderr 完整持久保存。实际完成 **44 次 VM、44 次原生数值调用、8 次原生 ABI 调用、44 组独立参考**；原检查程序给出 **586/586**，5 项跨案关系全部通过。无重试、无失败列表、无资格源码变更。

297 份原始运行文件、共 **702,556 B** 已全部按固定版本分块取回；实际目录集合与 RESULT 的 296 件前缀加 RESULT 本身完全相等，每份原始 UTF-8 字节、大小、SHA-256 和 Git blob 身份均复核。完整原件包已经 Git 全文读回，身份见文末。

这里关闭的是固定二维整数联合读出内核在这 44 个数值输入和 8 个 ABI 输入上的实际 VM／原生／独立参考一致性缺口。它不是整个编译器的 refinement 证明，不是 Cell owner 采用，也不是 PoUW 或广泛模型训练优势的证据。

## 固定来源和执行身份

| 项目 | 固定身份 |
| --- | --- |
| 编译器源码 commit | 4959d90065628ef211531e7272e74d4f980d11b3 |
| 实际 root tree | fdff72db1a19bb025a975bceb5e6e7366ddf7549 |
| 编译源码闭包 | 335 文件，5,080,659 B，运行前后逐文件 exact |
| qualifier003 源包 | 38de400a9b167c3dc79299a82a0d8741309931d1 |
| 根审阅批准 | 7cf33634ddf4dd6a4b477ea29ee52c25daa1c54d |
| 冻结 plan SHA-256 | 83a859c52ccca31052c0d580e40a28ef09ddadcafc189a7d271173795c36aa34 |
| qualifier003 driver SHA-256 | 4baac80af75096a73caed7986b00958c19c37bd92d5e6dc67a097e69bd6d8007 |
| 实际 build/link003 job | 1a2cfa9130a-17916-327 |
| 实际构建原件包 | 45d40db57b22f230a3afdec87de668f971e01ae6 |
| 实际 shared library | 30,232 B；SHA-256 c9384cdb0e5b0902d8e0907273e81057ec70a867c1786a248ebcfa84d01698b6 |
| 科学进程稳定 key | hepta-hia-x230-qualifier003-science-once001-ed6d |
| 科学进程 job | 1a2cfb928ab-17916-3dc |
| 派发请求原件 | 45de8c385d49270252878cc5a35c3cc9c6c043c1 |
| Python | /usr/bin/python3.12，SHA-256 665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a |

使用已经物化的固定源码，argv 为：

```text
/usr/bin/python3.12 -I -B -S
/home/qian/work/hepta-hia335-recovery-ed6d-001/native_qualification003/hia_joint_readout_candidate001/qualify_native_003.py
--plan-sha256 83a859c52ccca31052c0d580e40a28ef09ddadcafc189a7d271173795c36aa34
```

没有调用已安装的 HIA MCP profile。编译器来源字段保留真实 commit 与 root tree 的区别。003 独立于旧 root 构建及未读到的本地 qualifier002；没有将缺失的历史文件按摘要重造。

## 实际数量与失败、拒绝的区别

| 实际操作／状态 | 数量 |
| --- | ---: |
| 原行输入物化 | 1 |
| 汇编解析 | 1 |
| VM 调用 | 44 |
| 原生数值调用 | 44 |
| 原生 ABI 调用 | 8 |
| 独立参考 case | 44 |
| 参考 GJ 求解 | 24 |
| 对实际编码 q 的逐行目标核对 | 23 |
| VM 总步数／单案最大步数 | 8,264 / 256 |
| 数值检查 case／ABI case | 44 / 8 |
| 全部细项检查／跨案关系 | 586 / 5 |

44 个数值返回中，core status 0 有 18 案，status 1 有 5 案；其余 21 案为原合同的拒绝状态：10 有 12 案、11 有 2 案、12 有 4 案、13 有 2 案、15 有 1 案。这些负控制正确拒绝，均完整保留原生输出分配的哨兵字节，不能记作运行失败。23 个可输出诊断的数值案中，VM 和原生的全部 8 个 i64 与独立参考相同。所有数值案的输入分配和外部 canary 字节均保持。

关键结果包括：

- 正、负相关原行给出连续解分别为 `(500/481,-240/481)`、`(500/481,240/481)`；实际编码和返回目标与独立原行参考一致。保留跨 Cell 相关项的符号作用获得实际覆盖。
- SUM 整体倍乘及 MEAN 数据质量倍乘的预声明等价关系通过；MEAN 错误放大 prior 的反例仍产生不同解，没有被归一化掩盖。
- `qbits=0` 的正、负半格分别编码为 +1 与 -1，保留原 away-from-zero 规则。
- 编码退化案的连续解为 `(100/201,100/201)`，旧编码目标为 1，新编码目标为 100。内核如实返回不改进状态 1，没有把连续最优性冒充实际编码改进。
- 空 SUM 与零权重数据可以因 prior 出现数值目标下降，但记录始终 `pouw=false`。空 MEAN 拒绝。
- 最大合法统计／质量、INT64_MIN／MAX、范围超一、非法移位、编码溢出、非正 prior 以及三阶 Gram 行列式为负而二阶检查不足的案均进入预先冻结的验收规则。

8 个 ABI 原件还分别覆盖输入长 119/121、输出长 63/65、输入或输出长度 129、null 输入及别名指针。真实 u64 返回保留两个状态部分：前四案 core 20/21；两个超界 ABI 案返回 `1<<32`；null 为 `2<<32`；别名为 `4<<32`。全部 8 案的输入与输出分配前后逐字相同。分配由原 helper 保持存活；没有构造指向不存在内存的伪地址。

## 证据顺序和完整取回

每案顺序在固定 driver 和原件账本中一致：

1. 保存 VM intent。
2. 保存真实 VM 返回及其成本。
3. 保存引用该 VM 返回身份的 native intent。
4. 保存真实 native 返回及完整缓冲区。
5. 保存组合原件。

全部 44 数值案与 8 ABI 案的 **244 份候选阶段原件**先封存，之后才导入独立参考。44 份参考返回全部保存，再做 586 项比较。最终 RESULT 保存前有 296 件，连同 RESULT 共 297 件。

取回时使用 H 的固定文件 version 和 13 个有独立 chunk SHA-256 的读取窗口，完整原件 JSON 包为 809,740 B。没有把解析后再序列化的 binary64 数字充作原文件：原始数值 JSON 保持完整 UTF-8 字符串。额外只读回执审计将整数 token 解析为十进制字符串，使用 BigInt 和原 LE 字节核对 i64，避免大整数传输精度丢失；它未再次调用求解器、VM 或原生函数。

## 真实成本与资源读窗

| 度量 | 本次实际值与范围 |
| --- | --- |
| 入口至最终 RESULT 之前 wall | 2,400,977,389 ns |
| 同读窗 process CPU | 2,267,951,157 ns |
| rusage user / system | 2.177866 s / 0.090084 s |
| 进程 peak RSS 读值 | 33,920 KiB |
| VM 44 案已保存 wall 总和 | 1,600,873,198 ns |
| VM 44 案已保存 CPU 总和 | 1,579,135,281 ns |
| 原生 52 案已保存 wall 总和 | 773,335 ns |
| 原生 52 案 CPU 读值总和 | 0 ns，原计时粒度下的实值；不解释为零成本 |
| 本次只读打包成本 | 75,414,960 ns，另列，不含在科学入口 wall 内 |
| 原件总字节 | 702,556 B |

原生记录是单次 ctypes 入口及 wrapper 开销，VM 记录是单次解释执行；没有重复计时、稳态校准或相同测量边界的速度基准，不能用这两个总数推导稳定加速比。

外层请求为 45 秒、512 MiB、CPU100；进程内实际读回 `memory.max=536870912`、`cpu.max=100000 100000`。进程内 CORE0、dumpable0、CPU20/25、AS512 MiB、单文件16 MiB、单线程观察和默认 SIGALRM30 均在入口和结束读窗核对。原保留文件门仍为每件512 KiB／合计4 MiB。

cgroup 在最终 RESULT 之前的 `memory.peak` 为 **35,614,720 B**，当前内存为 35,606,528 B。这是截至该读窗的峰值，不是最终 RESULT 序列化／最后校验／stdio 后的完整终态峰值。结束后同原 unit 已 `not-found/inactive/dead/MainPID=0`，系统已回收该 unit，因此不能用事后默认 infinity 字段或不可用 MemoryPeak 代替运行时读值。未采集的完整终态峰值和 OOM 事件计数不作额外声明。

源包19个执行 pin、335编译文件、Python及所列系统 ABI 库运行前后完全一致；shared library 与 plan 的最终字节也复核。原 H 终态明确 `exit_code=0`、`timed_out=false`、`cancelled=false`、`output_complete=true`。

## 可支持的资格及仍开放边界

本次为冻结二维整数核提供了实际候选执行、有限输入对照、拒绝不写与 u64 ABI 证据。它支持 HIA 作为受界统计计算与显式拒绝接口的一个具体实现切片。

仍不支持以下扩张：整个 HIA 编译器的全输入正确性、任意平台／ABI 可移植性、全状态空间安全证明、一般大维 Cell 求解性能、普通用户轨迹的奖励真实性、owner 授权或采用、跨 Cell 分布式网络运行、PoUW、安全性弱点研究或全面替代 BP。该实验确实计算固定合成统计的读出系数；`model_training_calls=0` 表示没有调用既有神经模型或训练循环，不能解释成没有做任何参数估计。

## 原件位置与 Git 身份

远端运行目录：

`/home/qian/work/hepta-hia335-recovery-ed6d-001/native_qualification003/run-001/`

完整 297 件原件 JSON：

`/home/qian/work/hepta-hia335-recovery-ed6d-001/native_qualification003/publication-actual001/ORIGINAL_RUN_FILES.json`

- Git blob：`c00fe7f9e84ff4952bb444f6748686bcd3114200`
- 809,740 B；SHA-256 `afb5b610f095d48b559d2e4512a3600a46b069225e98336eb5bc1ee109cd0875`
- 已逐字 Git readback。

独立 RESULT 原文：

- Git blob：`d9f87fd7be8f993f5935a68b606e85b6847db93c`
- 50,167 B；SHA-256 `ac86f82eada17ad302e8fcbfe4b58ab6bdbf24174fb1d11bbe87f5f850432a87`
- 已逐字 Git readback。

本报告是对原始执行与完整回执的整理。原科学进程只执行一次；取回、摘要验证与打包未重跑科学。
