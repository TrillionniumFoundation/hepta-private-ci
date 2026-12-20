# 930 evidence 批量读取：V3 准备完成，原来源字节不变

本次 V3 准备任务 `1a293c33056-774e-c8ad` 的真实终态为 **succeeded / exit 0**。六个准备步骤均返回 0；549 项来源清单前后逐字节相同，最终补丁为 **0 字节**，工作树没有未跟踪路径。这闭合的是固定 930 来源的格式化及包范围 Clippy 修复准备；**该任务没有构建 helper，也没有执行测试**。后续 helper 与测试必须使用各自真实回执，不能由本报告推得通过。

## 实际执行与时间范围

| 步骤 | 原始返回码 | 实测墙钟秒数 |
| --- | ---: | ---: |
| 严格导入预先绑定的 Git pack | 0 | 0.12893127603456378 |
| 正常切换到固定 930 来源 | 0 | 0.04630614072084427 |
| 首次 `just fmt --base 782467a…` | 0 | 0.3797253002412617 |
| `just fix -p codex-hepta-evidence` | 0 | 176.16739001497626 |
| 末次同范围 `just fmt` | 0 | 0.37324665393680334 |
| `git diff --check 930bc64…` | 0 | 0.01626095501706004 |

这些值是每个步骤的经过时间；不表示 CPU 时间，也不包括全部外层调度、上传或回收成本。原日志显示 `just fix` 调用 `cargo clippy --fix --tests --allow-dirty`：其中 `--tests` 包含测试目标的编译检查，不是 nextest 或测试函数实际执行。完整警告和编译输出均保留。

本次 `process_start` 返回 `reused=false`，终态 `automatic_retry=false`、没有外层 timeout 或 cancel，stdout/stderr 均 complete、durable、synced，未截断、无日志错误。这里的一次 V3 执行不覆盖更早的准备尝试；[V2 失败原件](../evidence_preparation_v2_failure_20261220/)继续独立保留。

## 来源与既有阶段的边界

准备目标固定为 commit `930bc64fd0802318c3f744ffb446591d106fbd99`，tree `599eeb73b282b903135d3215c65fcfbe5d2bcaf7`。V3 driver 已在执行前的 `eddf0ddef6377205124866b1c2165224fd9b1eda` 发布，实际为 23,580 字节，SHA256 `42c22e2342ea381596feb511b2ddd750c55a5626f4360b3e37382d7b25506f85`；其完整远端读回与该提交的 [driver 源文件](../evidence_schema_batch_930_20261220/EVIDENCE_930_PREPARATION_DRIVER_REMOTE_RECOVERY_V3.py)一致。发布协议的提交与真正准备的 930 来源是不同身份。

导入 pack 为 134,877 字节/SHA256 `bf1446dcac50e721bb37d7a453bb114e880b2ff7bb870f7276e64025636427b3`。driver 保留先前两门的真实终态、完整原件保存确认和 postflight 后，才复用 clean 59395 工作目录并正常导入 930。先前精确回归返回 0、容量诊断返回 100，二者全部原字段仍在本次 result/preflight 内；本次准备成功不重分类旧容量 TIMEOUT。

实际清单为 **493 项原输入 + hepta-evidence 的 56 个跟踪文件 = 549 个唯一路径**。新增范围包括该包源码、migrations、Cargo/BUILD 等跟踪输入。本地只读复核已将全部 549 项逐项比对固定 930 Git blob，并确认其中 493 项与 59395 相同；56 项集合与 930 下该包全部跟踪路径完全一致。两份原始来源清单均为 102,557 字节/SHA256 `a3c1225ed103fb44dee0502539599fad50731e31c237e842fe372e4bfebccc4c`。

930 相对其直接父提交实际只改三份 Rust 文件：新增 `schema_manifest.rs`、`schema_manifest_tests.rs`，修改 `schema_validation.rs`。59395 到 930 的完整路径差异还含已发布研究报告及证据，原 result 没有将这些研究文件误计为三份 Rust 改动。Cargo.lock 在实际 before/after 清单内不变；没有生成待发布的后继格式化源码。

## Helper 观察不能替代资格

准备开始和结束各观察一次原 helper 路径，均为 `present=false`、`missing_error_type=FileNotFoundError`。这些观测只证明两个时点路径不存在，**消失原因和发生时点未知**。`helper_presence_and_identity_unchanged=true` 在这份结果里表示两次均缺失，不能读成成功验证了现存二进制身份。

原件同时保留此前已完成门记录的 helper 大小与 SHA；那是此前观察，不能转移为本次 helper 可用的证明。driver 明确 `helper_build_executed=false`、`tests_executed=false`，并要求测试前完成新的真实 helper 构建及身份绑定。本报告没有预测后续任务的退出码。

## 原件、公开表示与独立复核

完整 stdout 为 16,869 字节、14 行；stderr 为 33,405 字节、819 行。九份解码原件全部与回收 payload 核对；两份来源清单的每个二进制块 SHA、offset、同一 version、完整拼接身份均已检查。完整私有回收包为 368,166 字节/SHA256 `b54ef7f8ac5298f86e21699c85179378e31b4ad17ffeebeec82a29235604ffea`；启动原件包为 32,494 字节/SHA256 `4e28ba9a187736eb1cb6dd65baa5bddd0d3873fff122fad63fb44ba6fa78b119`。这些是原 operator 回执与本地保存身份，不是另行执行或 Library 更新声明。

公开 result、preflight、exit、witness 保留所有字段；来源清单和空补丁为原字节。两份完整日志仅作已声明的私有 home、SSH 目标、传输地址、邮箱及 nonce 替换后无损 gzip，不删行或警告。递归检查包括内嵌 JSON/JSONL，实际收齐 **本次和两个 `prior_gates` 共三个 launch nonce**，分别替换为可区分的占位符。实际替换值与映射只留私有目录。

公开 witness 的 `exit_sha256` 仍绑定**完整私有 exit 原字节**，不是脱敏公开 exit 的 SHA；两个嵌套旧 witness 同理。`PROCESS_RECEIPTS_REDACTED.json` 是完整 request/start/terminal 加回收元数据的派生表示，明确省略重复的 `text`/`data_base64` 传输载荷；九份文件内容已分别完整公开。完整原始工具 envelope 与载荷仍保存在私有回收包。大整数 fingerprint 通过 Python 整数保留，未经过 JavaScript Number 重编码。

原件和派生文本、gzip 字节身份见 [ARTIFACT_IDENTITIES.json](ARTIFACT_IDENTITIES.json)；本地只读复核范围见 [READONLY_VALIDATION.json](READONLY_VALIDATION.json)；全部公开文件的身份见 [ARTIFACT_MANIFEST.json](ARTIFACT_MANIFEST.json)。整理本目录期间没有运行 native、模型、测试或远端查询，也未修改 Rust、冻结 driver 或主报告。
