# 条件原生恢复 V2：资源合同修订的独立只读源审

本审查绑定冻结协议 `d537890d8bd066f48e57dfd0d4e7774e989018ed8e3dff8519d160936b9a9359`，只读源、既有结果和限额观察。没有部署或执行 V2，没有启动 parser、模型、HIA、patch 或 restore。结论是：**所审修订已消除已定位的 FSIZE 父子硬限额静态冲突；在该声明范围内没有剩余的执行前阻断。实际 V2 执行是否成功必须由新的原始回执证明。**

## 字节和差异

重算五份主源 SHA256，均与 V2 协议匹配：

| 文件 | SHA256 | 相对 V1 |
|---|---|---|
| run_replay.py | 2e3028f185736cdabe8863acfbd0605afa2dd469f12d25a8b20d5922e8b594a7 | 字节相同 |
| native_transport.py | c7126c4256972cb0f07264b541e753123fc1125adc85f2f81729e11d2feecb51 | 字节相同 |
| historical_quality.py | 429a1f0c4346c86a26213380a59795af3696830db21a31ed6c235d25e1692ba9 | 字节相同 |
| replay_engine.py | 9664fc246815e722417b7e432f3e702681247354723da55a9fe27b24e0a718fb | 限额快照、兼容门、FSIZE soft16/hard64、V2标签 |
| replay_support.py | 1893c4d41f0b8ab2e28527e2dcdc4c957941e348aec7acade2da318f7283f6ea | 新隔离任务目录 |

14 个科学输入的名称、长度、角色、SHA 与 V1 协议逐项相等，总计 350128 B。固定 child、768 项 patch、原候选 SHA、已知三行 FP32 fixture、原 HIA ELF 和对象、原 CPU 矩阵与原质量资格不变。`SOURCE_DIFF_FROM_V1.patch` 的范围与实际变化一致。

## parser 合同核对

旧 binary 仍为 `ac9ff7670a861deb3fe1f88c41df8f3bb0f391c43441c83477f618c8ea350664`，原构建 source 为 `2d6af0fc259986e2a048c1fc783b800fe987805f`。已完整读取并固定 `rea_model_worker.rs` 和 `rea_model.rs`：旧 `apply_limits` 按顺序把 soft/hard 同设为 AS 805306368 B、CPU 25秒、NOFILE 64、CORE 0、FSIZE 67108864 B。

V2 在启动 stdio 前读取全部五项 `getrlimit`，逐项要求 hard 为无限或至少可容纳上述旧 parser 请求。之后只将本次 harness 的 CORE 设为 0/0、FSIZE 设为 16777216/67108864，再读回、再次核五项兼容性和两个精确设置值。不兼容的外层 hard 会被拒绝；没有为突破它而启动提权或重设宿主限额。

对兼容的继承 hard，子进程可以在 hard 以内设置 soft；因此 worker 后续把自己的 FSIZE 设为 64/64 MiB 不再请求提高 hard。**16 MiB 仍只是 harness/controller 的 soft 限额，不是所有后代文件写入的 16 MiB 总上限。** parser 保持既有 64 MiB 保护；cgroup 512 MiB、CPU quota 100%、nice 10、180秒外层时限以及150秒内部闹钟仍按原协议分列，不能把 RLIMIT_AS 或 FSIZE 当作 aggregate RAM 限额。

## 新鲜只读观察的边界

已读真实只读 job `1a2c56ba221-49c7-1d7fd` 的三件原件，source SHA `7253ed57f80f0d08065fcfb6e71724e56d209f8181a3c487790b57a5eb99b8a6`，result SHA `8f613ca97d0141af34ab0c33ef56d8ce5d254daabbc3094b7142cd094d0a66fc`，execution SHA `ecebfed63c7378ad77c3e66de334d37e281c5d6cf59a391c373f575f22afa938`。源只读 getrlimit、proc 和 cgroup，并打印 JSON；没有 setrlimit 或 parser。

该新进程观测 AS/CPU/FSIZE 都为无限，CORE=0/无限，NOFILE=1024/1048576；同请求 cgroup 显示 memory.max=536870912、cpu.max=100000 100000、nice=10。观测初始 affinity 含4个 CPU，不能把它写成已绑单核；V2 仍会实际调用 sched_setaffinity 缩到1个 CPU。新观察可支持本次配方可行性，不重构已退出的 V1 worker 限额，也不证明 V2 已运行。

## 继承的安全与研究边界

未改变的三份主源继续实行：实际返回 artifact ID/path 的全文件核验，真实 HIA packed decision 的 low8 解析，仅合法 status=0 分支进行一次原生 restore，错误或未知状态不盲重试，EOF正常退出，保留已知失败和未决影响。HIA 已知 fixture 预期仍为 0/3→0/3；这是一项已暴露旧结果的控制流回放，不是新模型评价、盲测或质量收益。它没有新增可信外部结果回执、MCP PRICE 接口或生产 crash recovery。

V1 的资源冲突和失败仍需独立保留；本审查不撤回旧错误，也不以先前无条件 patch/restore 或 9489 次独立 HIA 数值资格替代 V2 的条件链执行证据。最新 `0d1` CI 和 FirstPassage 新 guard 资格不赋给这份旧 binary。
