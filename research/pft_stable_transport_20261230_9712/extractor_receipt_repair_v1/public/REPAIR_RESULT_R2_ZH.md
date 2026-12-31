# Laya 特征抽取记录修复 R2：已执行的有限验证

## 结果

新源码 `extract_features.py` 为 35,476 B，SHA-256 `a71e425c7db438b4e1dca0b0f8409ee38dc152626b2d63663dc9696ea8231563`。它基于固定 ffcf 的 28,678 B 源码，只修改终态记录、计数与六项依赖准入。一次新资格执行的 22 个案例、108 项断言全部通过；全部六份冻结源码与合同的执行前后身份相同。

实际完整子进程由 `wait4` 收到正常退出 0：CPU 0.253496 秒，父进程观察的调用区间 wall 0.2633413089970418 秒，峰值 RSS 25,344 KiB。调用区间从 Popen 前开始，含启动和清理；父监督器另记录写回执前 CPU 0.04714955300000001 秒、wall 0.30955475399969146 秒。wall 存在包含关系，不能相加。测试体自身 CPU 0.05581312099999999 秒、wall 0.05832001000089804 秒，不替代完整子进程成本。

实际资源为 CPU 15/20 秒软/硬上限、AS 512 MiB、FSIZE 2 MiB、NOFILE 128、CORE 0、affinity `[0]`、nice 15；wall 上限 30 秒、清理宽限 5 秒。没有触发 kill，没有未知终态或自动重试。模型载入、前向、NumPy/Torch 导入、云派发和生产权重写入均为零。

## 修复的三个问题

**终态失败有单次、有界的回退记录。** 终态 JSON 仍使用独占创建。编码、预算、文件创建、部分写或关闭失败时，不覆盖已有部分文件，最多输出一次 64 KiB 的 stderr JSON，保留原请求状态、六项实际累计计数、成本快照和近期阶段。回退自身失败后直接退出 1，交外层保留已有日志与未知字段。64 KiB 是唯一回退 JSON 上限，不是包含解释器诊断的整个 stderr 上限。

初稿 c7 的独立静态审阅发现 write 成功而 flush 失败可能再次尝试回退。该初稿与审阅原件保留，R2 增加 recording_failed/fallback_attempted 状态，阻止重复输出和重新标记首次请求状态。本次实际 main 控制案例覆盖这一路径。

**API 返回和完成验证分别计数。** 原 `model_loads/full_forwards` 保留 API-returned 定义；新 `validated_model_loads/validated_full_forwards` 在相关检查完成后增加。完整成功门要求 attempted、returned、validated 分别都满足 2 次模型、98 次前向。基座验证数不代表随后 adapter 恢复已完成，后者仍有自己的阶段记录。

**六个直接依赖必须精确匹配。** `torch/laya/transformers/tokenizers/safetensors/numpy` 的版本锁必须完整非空，并在本模块科学库导入前核对 distribution metadata。记录中途观察到的版本前缀和不匹配键。它不替代实际导入源码身份、传递依赖或 BLAS 语义验证。`--validate-only` 只核锁的格式，`dependency_versions_validated=false` 保留。

## 验证覆盖与实际含义

七个 Receipt 故障/持久化案例直接调用真实函数；另一个案例执行真实 `main(--validate-only)` 与 Receipt，仅以显式 metadata preflight stub 隔离其终态控制流。九个无效版本锁、一个有效锁以及三个受控 metadata provider 案例核对版本门。最后一组用 AST 核计数、完整覆盖条件与退出码连接。

故障注入在临时目录实际创建部分文件，并在回退后核对未被改写，同时模拟 ENOSPC；没有声称机器实际耗尽磁盘。控制临时目录在资格结束时清理。metadata provider 使用固定测试版本，没有把它当真实 Laya 环境。AST 组是结构验证，没有假装执行模型载入或 forward。测试中的非零计数是控制夹具，实际模型调用数为零。

现有两个父模型、数据 SHA、数字路径、原 hook、数组格式和科学任务上限均保持原定义。独立审阅没有要求重跑以前的模型任务，本轮也没有重跑。

## 历史实测与新版本的分界

并发提交 `f2083b1f64159df99676eb64cf7ead0c56fdd7d3` 已公布旧 V3 路线的 98 次真实 Laya 前向与 491 项内容检查。其原始特征和历史运行仍属于原事件，不会因本补丁重新生成或被算作本版本实测。正式新抽取需使用本版本源码 SHA、实际六依赖锁及完整资源准入；本资格不能代替该环境条件。

`VALIDATION_SUMMARY.json` 的历史 metadata-only 原件保持不变。新的 `RECEIPT_REPAIR_QUALIFICATION_V1.json` 单独描述本次结果。完整原始操作器、资格源、freeze、两版 peer、stdout/stderr 与结果已进入独立保全包。公开摘要不含原模型私有输入、adapter 或生产路径。

## 身份

| 对象 | 字节 | SHA-256 |
|---|---:|---|
| R2 source | 35476 | a71e425c7db438b4e1dca0b0f8409ee38dc152626b2d63663dc9696ea8231563 |
| 新资格 source | 19827 | d7f025ab6b55b9efac1b5d7c179a48e90171c3f5575ceb4673329d57b6cd1690 |
| 操作器 source | 9578 | e245a8212ddbdb2d6fbb31f9d083465d2356a58b31cf095998ba3b3411e4cc15 |
| 执行前 freeze | 2186 | a193a1a65a9cfe9bb08e4b19ed6d6e0a4a959b7f80ef6098b28e1ca4458664ad |
| 实际资格结果 | 3404 | 6593209c03cf4d8fc4d86c9291d6f63a5f3459064eaeedd96132882e2884c6a1 |
| 实际操作器结果 | 5795 | 5ade2505207807e408544b698ac667faa4fbe61ba143876979eb44a7bb58497d |

本次闭合的是这三个源码缺口及所列有限失败路径。独立 holdout、真实候选质量、云未知终态、多节点成本与 HIA 原生能力仍按各自证据处理。
