# 在线 Schur 单次资格合同 V1

事件 hepta-online-schur-exact-qualification-d01ae8c518bc-v1。仅固定保存数据的数值正确性资格，0 native forward、0 新目标、0 BP、0 用户轨迹、0 模型发布或采用。此文和启动器准备不表示事件已执行；须由 root 审阅完整 EXECUTION_FREEZE 后另行启动。

## 固定输入与方案

原 12 文件 kernel-candidate 保持原字。来源包括固定 round0 四 Cell 的 2560×8 X、2560×15 Z、2560 y，及原 COLLOCATION_ROWS、整数 moments、全部 16 面解和 f64 向量、实际保存 EMBEDDED226。只解码保存数组，不重建 P15、不生成目标、不调用旧 solver。复制自三个完整原包的少量文件，有逐原包 manifest 校验；本包不冒称包含三个完整包。

每 Cell 固定取 sample positions 0..7 的 t0 八行作为删除/追加 batch。首先逐字证明其 23 列都等于保留的 sample 8/t0 行；失败立即记该 Cell FAIL，不换行。该条件保持删行后设计张成空间，仍必须经过实际正定门槛。Y 可以不同。

用 2552-row keep shard 和 8-row held shard 分别构造 raw moments。独立 full/base 分解，full moments 对原整数 K/q/c，v/R/S/t/C 对原保存 Schur；P 逐项检查 A P=I。执行八次删除、八次添加、8-row Woodbury、raw shard 合并；比较所有数据矩、总矩及 P/v/R/S/t/C，不只看参数。固定重标 d'_j=d_j+(-1)^j、dy'=dy+1，独立重标 shard 再分解，对照状态重标及回返。full/rebased 各四面全保留，对照原全部有理 theta、缩放 w/rho、SSE/dual/KKT、全部 f64 字节与预定选面 3/3/2/3。

Cell 4 另用固定权重 (2/3,5/4,1/2,3/2,1,1,0,1) 验证正权单行/批量、合法删除和零权成员保留；lambda=1 控制以原保存初始 EMBEDDED226 的实际 23 坐标为固定 anchor，分别 fresh-build、append、batch、merge，逐元素检查先验仅加一次。这是独立数值控制目标，既不替代原 SSE，也不声明生产 g1 授权。所有 stages 与 failures 保留。

拒绝例：重复 key、删除权重不符、坐标域不符、重叠 shards、秩一 shard 不正定、prior 不符，以及 max_operations=1 的未提交更新。没有伪造来源撤回或持久 owner 测试；没有为未测的所有 downdate/异常分支资格盖章。

## 数值和成本

全成功计划 171 stages、31 组全数值状态对照（其中 1 组只比较数值而检查零权成员另增）。每组比较 1617 个矩/状态标量；另外完整原始矩、AP=I、face、prior 对照均有实际计数。计划 kernel：12944 row moments/scaled observations，20 完整 reduction，30 LDL 尝试（20 大分解、4 预期秩失败、6 小 batch），624 RHS，32 exact faces、32 f64 faces、8 四面选择。初始大 reduction 含 P 的 21 RHS+v 的 1 RHS+R 的 2 RHS，共 24，绝不记为 3。

每次调用独立 Meter，最多 8,000,000 算术尝试/16,384-bit 分数。charge 超预算会先增加 1 次未完成尝试再拒绝；COUNTS 单列 unexecuted_over_budget_attempts，不能把全部 attempts 当完成运算。JSON/分数解析、序列化、哈希、比较、平台开销属于实际 wall/CPU，未冒称也计入二元 Fraction 次数。reference 乘/加/减独立计数，不与 kernel 混记。

成员迭代器由本有界 driver 预先物化为固定 tuple，最多 2560 行、batch 8、shard 2。旧 API 在 tuple() 后才检限长，不能据本资格宣称拒绝不可信无限 iterable。Immutable 旧状态与成员还要执行末尾读回比较。

## 资源与终态

唯一新 ROG 目录；不访问任何 retired Rust target。Python -I -S -B -X pycache_prefix=/dev/null，标准库，1 CPU quota，AS 与 H MemoryMax 各 512 MiB；inner CPU 180 s / wall 240 s，H outer 265 s，16 MiB 全输出/4 MiB 单文件，512 KiB 控制预留。CPU soft 180/hard 181 是保存异常前缀的 OS 设置；实际超过 180 的结果不通过。fresh MemAvailable≥1 GiB/free disk≥128 MiB，只是准入快照不是资源预留。

选中免费 Colab 私有 PROCESS_PROFILE 为45CPU/60wall；不合本预算，故用 ROG。Kaggle fresh HTTP_ERROR 原记录保留。没有扩大 profile、改 private/public 或分配不匹配实例。

运行目录 create-only；任何 preflight 拒绝消耗本 attempt，0 自动重试。前后全输入/源码/外部运行时 pins；实际 ArgumentParser + parse_args 与 stdlib dataclass 路径在 metadata probe 走一遍，probe 不导入任何数学模块。正式运行仅在前检后加载两个严格 path/SHA 绑定的私有模块；不使用宽泛 import allowlist。source/runtime 后验不符即 FAIL。

普通异常保留事件行、stage 计量和输出前缀；SIGKILL/OOM/外部取消可能阻止 Python final receipt，H 权威终态和实际前缀为准。缺失文件不能当通过。结束需独立全文件回读再镜像 main，不自动扩预算或改参数。
