# 固定 hidden → 原 basis → typed feature → B 校正资格结果

冻结提交 `358cf2055f707f80e25a39a6eeae35ea3a5b55ff` 的唯一一次资格已完成。16 项验收检查、原 16 项拒绝案例和新 19 项 producer 拒绝案例全部通过。新组合接口实际从原始 F32 hidden 计算 φ，并经既有真实 shard loader 和原 F64 correction 完成全部 96×50304 logits。

## 数值结果与检查计数

| 项目 | 实测 | 执行前固定的门 |
|---|---:|---:|
| Rust φ 对原 96 行 cached φ 的最大绝对误差 | 2.220446049250313e-16 | ≤ 1e-12 |
| 原操作顺序 NumPy φ 对 cached φ 的最大绝对误差 | 0 | ≤ 1e-12 |
| 全部 4,829,184 个 Rust logits 对冻结 v1 基准的最大绝对误差 | 8.881784197001252e-16 | ≤ 1e-8 |
| 三个固定归一化 fixture 的最大绝对误差 | 0 | ≤ 1e-12 |
| 顶层验收检查 | 16/16 | 全部通过 |
| 原 consumer 底层拒绝案例 | 16/16 | 原源码字节不变，全部拒绝 |
| 新 producer 底层拒绝案例 | 19/19 | 全部拒绝 |

**计数有重叠：**35 个底层拒绝案例的通过情况被 16 个顶层门中的两个聚合门引用，不能相加为 51 个独立验证。三个正向 fixture 的分支和值也对应顶层的两项门，不是额外独立数据样本。

NumPy 重算 φ 的 raw SHA256 与原 cached φ 完全相同：`1f6e37312971a4436a02e4c81ad4906c16d7b30a1874cf5c5c06701e22c3e791`。三个 fixture 的 native/NumPy 输出也字节相同。Native 96 行 φ 的独立 SHA256 为 `253b2110053f7c1274ccd71da8a476bafdc32b4b154073d6d503389baaed455c`，符合允许 F64 累加顺序差异的冻结门。[完整逐行误差](RESULTS.json)与[具体拒绝结果](RUST_REPORT.json)保留在原始报告中。

## 输入与源码身份

使用原训练 64 行及保护 32 行 hidden，原 basis、原 base logits、真实两宿主训练产生的两个 B200 参数块，以及先前 v1 已归档的全量 NumPy logits。没有重训、重新生成 basis、访问 dev/test 或执行新的 backbone。新增独立样本为 0；三个数值边界 fixture 不计入数据样本。

冻结 checkout 是准确 commit、干净工作树。分别核对了 301 个实际 crate 文件、6 个产品源身份及 25 个资格输入；其中身份集合存在重叠。另独立核对 307 个实际编译输入，全与本次冻结提交对应的文件相同。复用了冻结前已经编译、摘要不变的二进制，没有为结果修改源码、门限或编译 flags。[远端冻结预检](FROZEN_SOURCE_PREFLIGHT.json)和[实际启动预检](SOURCE_PREFLIGHT.json)记录完整身份。

| 绑定对象 | SHA256 |
|---|---|
| SOURCE_MANIFEST | b8659f564c81f0eb95951583048f87114c21dee18f934036140a39c0ac9a8acc |
| PROFILE | 6d4bc6086d9d59a727da5133c44e9e4b603e7ad79e886fad7b28982ddcad117d |
| VERIFICATION_PROTOCOL | 4ad4f4ae9e0c01187ea8ee04eb83b326a1818a9834171c45923546f84d23d673 |
| 编译收据 | 6c5b8e1e4ad4827379fc5238a82204f13f5af0275d9ee1d26af36a0d55c5e9a1 |
| Native 算术版本 | f66546a7b28816c5ffdd2b41b96618b7cc63f24203f1bd924bc837cb728e1a4b |
| 实际二进制 | 4d2f09e9c431b1561d43fd5801ec612a951217a67c039c50075cf2e90037e687 |

## 执行与成本

唯一科学 job 为 `1a2b8f5b24d-49c7-c71`，退出 0，无重试。源取得/预检 job 为 `1a2b8f4d041-49c7-c61`，同样退出 0。

| 测量范围 | 结果 |
|---|---:|
| 资格子进程 launch → exit，单控制器单调时钟 | 1.967731852 秒 |
| 外层入口 → 收据 | 1.989091553 秒 |
| H 记账 created → terminal publication 两时间戳之差 | 3.133 秒 |
| 资格子进程 CPU | 1.744757 秒 |
| 外层自身 CPU | 0.039246 秒 |
| 资格 cgroup 内存峰值 | 427577344 字节 |
| 本次准确冻结源码取得与预检 | 17.945001292 秒 |

实际 `cpu.max` 是 `200000 100000`，`memory.max` 是 `1073741824`。BLAS 为 1；运行进程的 CPU affinity 允许 32 个逻辑 CPU，因此此结果不表述为单 CPU affinity。Rust 计算路径为顺序实现。

之前的失败准备、成功格式化、编译、本次固定取源和资格五段受管作业体内计时合计 60.514610768 秒；它不代表整个研究会话耗时。原失败和编译成本继续保留，未从账面删除。四个小数组回收为 14256 应用层字节，回收批次耗时 19.031 秒；另有 43940 字节原始文本证据回收，未精确单独记录该文本传输的墙钟时间。回收不计作资格计算时间，Git wire 流量及 MCP/JSON/base64 封装开销未计量。[分阶段费用](PHASE_COSTS.json)给出测量边界。

## 留证与未下载范围

本轮所有远端原件保留在同一独立任务目录。12 个二进制工件共 84581040 字节；四个小输出已下载并核对 H chunk SHA 与原始运行 manifest，其余 84566784 字节继续保留远端。

完整新 native logits 为 38633472 字节，SHA256：`06fc03a0eca9522f9b5541672eba7e738bad4a83d83c6d024ba09fc892f68e81`。原冻结 logits 基准保持既有 SHA256：`63ba3cad8d1ac8e897a447559417dd8ab6908287d8038832c1fc92d2eaef6df6`。未创建替代全 logits 基准。[完整远端数组身份](REMOTE_ARRAY_IDENTITIES.json)逐个列出相对于该任务目录的路径、大小、摘要与是否已下载；其中两个 malformed tensor 是原拒绝测试的独立负例，不是修改后的训练参数。

公开包只对调用命令中的个人绝对任务路径作明确替换。原始调用、收据和完整摘要仍保存在私有交付目录；[回收检查](RECOVERY_CHECKS.json)记录原件/公开版本身份与替换方式。

## 此结果关闭的范围

已验证的闭环是：**原始缓存 F32 hidden → 原始 F64 basis 与固定归一化 → 不透明 computed φ → 既有真实参数 loader → base + Bφ**。新组合 loader 在加载时检查 checkpoint 绑定，forward 又检查 feature contract 与 checkpoint 绑定。

这仍是针对已给定 hidden 与 base logits 的条件性资格。它不证明在线 tokenizer/backbone 产生这些输入，不证明二者属于同一次在线模型执行，也没有完成生产 caller 迁移、完整 Agentd actor 编译/启动、CURRENT registry 发布或生产路由激活。旧直接 φ 接口仍保留兼容。本轮不是完整模型训练或新的泛化证据。
