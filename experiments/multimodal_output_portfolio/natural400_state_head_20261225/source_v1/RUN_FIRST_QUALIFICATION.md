# 首次固定十项组合资格：执行合同

本文件对应独立 `hepta.natural400.state-to-head.v1` 来源域。旧 25/28 与 core v2 的源码、资格原件均保持不动。此候选交付时只有源码与静态 AST/compile；没有数值资格、模型或参数更新。

## 固定入口

专属目录为 `/home/qian-qi/work/ndu-natural400-composition-29c21622-20261225-v1`。science 在 `source/`；outer 在 `source/execution/`。首次输出必须为 `first_qualification_v1`，已存在则拒绝，不换名自动重跑。

根代理将完整 source/executor 实际推 Git 并逐字回读后，提供包含全部成员的真实 `ROOT_ACTUAL_PUBLICATION.json`。不能从预期 SHA 或本地 AST 结果编造 publication_verified。

唯一 normal h 命令模板：

```text
/usr/bin/python3.14 -I -S -B <root>/source/execution/supervise.py
  --commit <根代理实际发布的完整 40 位 commit>
  --executor-manifest <完整 EXECUTOR_MANIFEST.json 的 SHA256>
  --publication <root>/ROOT_ACTUAL_PUBLICATION.json
  --output <root>/first_qualification_v1
```

尖括号是待实际发布值，不是可直接运行的占位凭据。执行 key 固定 `natural400-composition-10-first-29c21622-20261225-v1`。同一未知作业只观察原 job/key，不另起尝试。root 未发布/授权之前不得调用本命令。

## 资源与环境

normal h ROG 配置：timeout180s、CPUQuota100%、MemoryMax1073741824、nice15。outer 是 -I -S -B 标准库；child 是 -I -B，使用原 NumPy 正常 site，不带 -S。四个 BLAS/OpenMP 环境变量和 PYTHONDONTWRITEBYTECODE 均锁定。沿原 ENVIRONMENT_LOCK 原字核 Python3.14.4、NumPy2.3.5 及实际二进制、模块来源、加载库和前后身份；不安装、替换或假称云环境。

child 自入口起 work105s；outer child wait120s、outer 调度预算150s、operator180s。child CPU软/硬100/105s，AS1GiB，单文件96MiB，CORE0，单个已允许 CPU affinity，nice15。完整 raw recorder96MiB、4096文件、单数组16MiB，science ZIP96MiB、outer ZIP192MiB。不减少原件来满足 cap；超限保留失败与已有完整前缀，不将部分产物标为成功。

## 固定矩阵与计数

完整十个名字和实际计数字典同时固定在 PROTOCOL 与 PLAN_FIXED，outer 逐项比较。顺序：interior、upper、lower、boundary、feature_not_state、target_keyword、changed_head_output、changed_readout_output、different_head_owner、reassociated_readout。

成功预期为 4 composed forward/4 readout forward/3 旧 head 成功，加 upper 内的 1 旧 head 拒绝；7 次完整 head 计算、28 个 head blocks、56 个 batch-block examples。三个 pullback（composed/head/readout）各 1，独立线性参考 1；还有全部 owner/state setup 与六个拒绝尝试。不能只报十个最终标签而漏实际费用。Forward 比较573792坐标，VJP813536坐标；前者逐字，后者精确数值允许有符号零但原字全留。

## 完整原件与终态

child 保存 fixtures、全 812736 参数、全四 state、每次 call 请求/返回/错误、实际 output/raw、所有 cotangent 与代数参考、比较行、计数、源码/环境前后及第一异常。固定内容寻址只去重同一原始字节，不省略逐调用结构。

outer 保存真实 publication、全部 source/executor 原字、完整 stdout/stderr、child 身份与终态、全部 science、其原始 ZIP、FILE_MANIFEST、CRC/SHA 与独立回读。child JSON passed 不能替代真实 process exit0、完整 durable 日志和外层 archive 验证。

首个非预定失败即停本版本，不改阈值、不重试、不补跑旧25/28。只有明确收到原 normal h job succeeded、exit0、非 cancelled/timed_out、完整日志，并且 outer/inner 的全部 guard 都通过，才能报告本十项实际通过。未执行之前所有计划计数仅为预注册预期。
