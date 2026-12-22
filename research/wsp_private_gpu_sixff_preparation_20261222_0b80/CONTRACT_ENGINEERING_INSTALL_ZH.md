# 独立私有 T4 合同：33项工程资格与一次安装

本阶段完成 `private-t4-process-180-v1`、33项 CPU 工程资格，以及 ROG 上43文件的仅新建安装。33项全过，安装原进程 durable exit0，732649字节全部独立读回相同。本阶段没有 provider、Torch、GPU 或模型调用；六次完整前向属于后续独立科学事件。

## 合同变化与边界

原私有合同仅CPU60秒/1GiB地址空间，原public profile拒绝private输入。新schema、profile、独立入口保留这两条原源和原wrapper/map逐字不变，不操作旧CPU/public/fee请求。正式链保留账号身份、intent、私有清单、所有权、输入前后SHA、唯一派发、收集与释放；私有字节仅走认证上传。

子进程180秒wall、240/241CPU软硬限、nice15、两核affinity。地址空间继承且不修改，Torch前须无限。主机可用RAM至少8GiB、swap0；核有限cgroup容量/current headroom，或单列Google VM物理容量分支。实例至多16GiB，不是子进程独占6GiB，也不是runner写入的cgroup。自有进程组按名义100ms采样RSS6GiB和CPU240秒，保留实际间隔与超限动作。RSS采样不是硬聚合隔离，瞬态越界、共享页重复计数、session逃逸与driver内存范围均保留。

仅T4/compute7.5；总显存至少14GiB、可用至少8GiB。Torch allocator3GiB不覆盖全部driver。输入最多16文件、单个4MiB、总8MiB、ZIP9MiB。终止权限来自自己创建的进程组和原start-ticks；SystemExit(0)不当科学源正常返回。文件与父目录fsync分别记录。

## 唯一工程结果

协议 SHA256 `94abd170b54c28e01678313bb61c7070092f7547d268e05b234dc09f22fa1495`；测试源 `de569507660c632efef2888a697cf30affb7c6eb7d9aed6982be300aed611d33`。协议原状态不反写，由另存ROOT_APPROVAL授权原字。

原事件 `wsp0b80-private-t4-contract-engineering-v1` 得33/33 PASS，含旧源不变、闭合schema/profile/source、owner拒绝、public拒private、模拟UNKNOWN不重派、RAM拒绝分支、RSS/CPU超限和一个实际小进程组。真实provider/model/GPU均0；模拟provider不能当真实云生命周期。

RESULT SHA256 `8ba1a0175108751d76892eb870dc590ee4fd8ed9d493007511cfcf7ca077295d`。父测量起点至post-fsync CPU0.429989183s/wall0.748588694s；reaped小子进程CPU0.032383s。父/子maxRSS均26898432B，子值是最大值而非和/差。父5秒、子1秒为分开RLIMIT，不是聚合6秒硬限；不把测量段称完整启动/teardown消耗。

## 一次安装与全字读回

冻结安装计划 `a427cca65943dad9239de0bc373ffc1767c16a63240a55d589d429a78d38dadc`，安装器 `d66542cb4a27b6f3ab83ced13e7d355fbf3c86105268a2e7cf5223636a329344`。43目标/35不同对象均预先固定。

H job `1a29cd3cfbf-d253-8d86` / key `wsp0b80-private-t4-contract-install-v1` succeeded/exit0/output durable完整，未取消或超时。stdout471B/stderr0；CPU0.015986386s/wall0.110875014s/maxRSS22114304B。H资源请求不冒称独立证明的全部kernel cgroup门。

新建两个private-t4 release、独立map和两CLI。旧map前后SHA均 `973439ee345c376dccdf9a3d1eb8c3e7acefdd3a7c2422003c21b461e596d417`，旧wrapper未写。43文件732649B按固定版本全字相同。安装RESULT `571989713c07e094b98de4faea345cba697aa93278325ac1caf0f0bcd65f0daa`；独立读回 `a9c180a1d0d008dc2532ef46a433f0d308f3590e3fc81fcc84aede3605738d07`。

公开仓库只保存通用实现、有效差分与工程证据；私有trace/adapter/账号原回执不公开。当前候选以CANDIDATE_SOURCE_MANIFEST为准；旧adoption diff是撤回草案，不是已安装差异。未改Rust MCP或服务器二进制，未冒称全Rust发布测试。工程通过不证明云可用、框架兼容、原ROCm数值等价、模型收益或NDU。原Pocket失败与UNKNOWN独立保留。
