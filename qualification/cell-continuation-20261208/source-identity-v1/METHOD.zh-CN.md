# 源码递归身份与无环估计器描述符

实现提交：`c9f1362d9cc61830173d7676edf91a0b4800df5e`。
这是恢复后的新源码 epoch，不宣称找回旧 service artifact 的原字节。

`source_manifest` 以包目录为根收集全部相对 `.py` 路径及完整文件 SHA256，
包括嵌套 `source_memory_domain/`、helper 和测试文件。不同目录下同名文件分别保存。
复制到其他目录不改变摘要。观察到软链接、硬链接、越界路径、非普通源码文件、
不可读子树或读取期间的文件变化时拒绝。
这些检查用于静止的可信 checkout，不宣称能在恶意并发路径替换下建立原子文件系统快照。

每个 mode 的估计器描述符绑定：

1. 完整原 checkpoint 文件 SHA256，并核对 `canonical(saved) + newline` 的实际身份。
2. 完整 mode memory snapshot 的 canonical SHA256。
3. 完整校准 mapping 的 canonical SHA256，包括数据 SHA、来源组和旧 mapping 自摘要。
4. 递归源码清单与运行时语义对象的 canonical SHA256。
5. 现有 `hepta.software-inference-request.v1` 字段合同与验证器。
6. 原始计数分数、logit 校准、最小分数及 public SHA 平局规则、proposal 门槛和 fallback。

只有旧 `select` 返回 `propose_candidate` 才采用其 selected index；其余分支选择
最小 public SHA 的候选。每次的 request ID、candidate ID 值不参与估计器摘要。

计算顺序是：描述符 → 描述符摘要 → legacy 域绑定 → 域评估 → 外层 Policy artifact。
最终 artifact、域绑定、域评估、PLAN、PID、请求、时间和绝对路径均不进入描述符。
完整 Policy artifact 可以包含这些下游记录；它的文件摘要与描述符摘要是不同身份。
旧 53d 域仍然缺失，评估结果继续为 `UNBOUND`，风险数值只能用于研究诊断。

8 项实质测试通过，涵盖两个 mode 的完整 snapshot 绑定、完整 calibration 元数据、
错误 checkpoint 与 snapshot、嵌套源码变化、迁移路径稳定、软/硬链接、越界路径、
运行时身份变化以及下游 artifact 不形成自指。实际 tool 返回保存在同目录。
随后运行原 `just fmt --base 1dce294...` 成功，封存 Rust 原件检查通过；
该阶段没有 Rust 变更，Python 位于原 formatter 未注册的 experiments 目录。
没有候选程序、模型 forward、fit 或新科学标签。完整冷进程服务接线由下一集成阶段记录。
