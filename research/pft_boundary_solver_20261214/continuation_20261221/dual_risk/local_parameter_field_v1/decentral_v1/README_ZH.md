# 固定 33-cell 凸问题的两节点重放

本目录提供准备协议和完整源码；物理求解必须在这些字节发布后另行绑定 commit 与 SOURCE_MANIFEST.json，再按固定身份执行一次。准备阶段只提取冻结 q/s/alpha，做了小型合成检查，没有求解这组 33-cell 实例，更没有模型或第三面板操作。

## 文件与范围

- PROTOCOL.json：固定 owner 分区、80 次内二分、65 点网格×8 轮及最终一次查询、数值门与资源上限。
- INPUTS.json 与 INPUT_EXTRACTION_RECEIPT.json：仅来自 FIELD.norms2、FIELD.margins 和 fit RESULTS.alpha，保留源文件身份；没有 hidden、标签或第三数据。
- shared_dual.py：纯标准库局部根、同算法中央参考、原坐标 loss/energy/KKT 及强凸残差下界。两 owner 的结果只作诊断，不生成或覆盖实际 FIELD.npz。
- controller.js：H 工具编排函数 runDualRound(tools,config,state)，一轮一调用，便于在轮间优先处理真正实际验收。每轮两个固定节点并发，原始请求/输出及失败均持久化；未知终态不能新建身份重试。
- analyze.py：仅读全部回执，核每个原始 INPUT 的 SHA、q/s/共同 lambda 与冻结数据的绑定、每轮归约及区间选择、最终全部 33 个系数的原预算、能量和残差，再与中央参考比较。
- PROOF_ZH.md：共同乘子精确等价的条件，以及独立 local 预算严格次优的解析反例。
- HARDWARE_PREPARATION.json、PREPARATION_CHECKS.json、CONTROLLER_PREPARATION_CHECKS.json、ANALYZER_PREPARATION_CHECKS.json 和对应 check 源码：真实节点只读观察与无真实数据的准备核对。

## 执行接口

worker 接受一个 UTF-8 JSON stdin。每个包必须有 mode、worker_source_sha256、protocol_sha256、inputs_sha256、cells。owner 包另有 owner、round、lambda_hex；central 包另有 alpha_hex。所有浮点值按 float.hex 编码。

worker 可以通过已绑定的源文件执行，也可以通过 `python3 -I -B -c <同一完整源字符串>` 传递；它从原始 -c argv 或自身文件读取源字节并核对 SHA。输出路径为显式 home-relative 新目录，拒绝覆盖旧目录。每个进程保留 INPUT.json、RESULTS.json 和 COMPLETION.json。

中央先运行同一 source 的 central 模式，保存完整 8 轮轨迹和最终系数；中央 INPUT/RESULTS 原字节收集到 run_v1/central/。它不安装到模型。

协调函数 config 包括已核验的 worker_source/worker_sha256、protocol_sha256、inputs_sha256、解析后的 inputs，以及 ROG 上的 public_directory/private_directory。初始 state 为 round=0、low_hex=0x0.0p+0、high_hex=0x1.0000000000000p+0、started_unix_ms=当前时间、failed=false。

逐轮调用后必须保存返回 state；failed=true 或 receipts_persisted=false 时终止后续计算，使用原 job 身份查证和保留，不重新发起该轮。仅成功到 round=9/completed=true 才进入完整数值复核。控制器已固定 owner 别名 rog/ai395、18 次最大进程、50% CPU quota、128 MiB 内存、nice 15、每进程 30 秒及控制窗口 1800 秒。

每轮返回的 round_accounting 包含包括两次回执发布在内的工具时间/字节。调用方将九轮聚合为 CONTROLLER_ACCOUNTING.json：

```json
{"rounds":[{"round":0,"calls":[],"wall_including_receipt_ms":0}]}
```

实际文件必须有全部 9 项及真实 calls；上面只是字段格式。记录中央进程原身份、原始输入输出和中央编排开销；owner 公共回执不包含私有登录路径或运行会话标识。最终核验报告发布本身的开销位于测量窗口之外，需如实说明。

## 原字节复核

在本目录中，取得正式回执后运行：

```bash
python3 -I -B analyze.py \
  --study . \
  --artifacts run_v1 \
  --central run_v1/central/RESULTS.json \
  --output run_v1/INDEPENDENT_NUMERIC_REVIEW.json
```

output 必须不存在。复核器也检查 ../cloud_fit_v1/run_v1 中原候选与拟合回执身份，不能只拷贝部分目录后跳过这些绑定。

若需要离线重放中央算法，应使用新的输出相对目录，并保留原输入原字节：

```bash
python3 -I -B shared_dual.py \
  --output-relative HeptaRuntimeTasks/pft-localfield-central-replay \
  < run_v1/central/INPUT.json
```

这会产生新的诊断，不改原候选，也不替代已经冻结的两节点记录。

## 解释限制

原预算用全部 33 个系数重新计算 loss<=alpha；两个局部浮点和的归约可能与一次 math.fsum 相差一个 ulp，所以不能只检查协调端的缓存可行标志。浮点强凸下界未做区间误差包围。

批量方案用更多标量工作换更少逻辑轮次。节点已有负载不同，且 H 工具编排、解释器启动和序列化可能远大于标量计算；这不支持速度提升、完整模型去中心化训练或隐私/安全聚合结论。ROG 和 ai395 的实际源、输入、进程终态和成本必须独立于任何“算法已通过”的标签保留。
