# 自然 memory 的反馈梯度与零 projection 初始化

本审计仅读取已发布源码和保留的原始源闭包，不读取私有 bank、不构造模型、不重复科学资格，也不修改已冻结的自然研究协议。

固定 core 提交：a20f39b0358bfd516f9cd217b08cdde7f583448b。

## 观察与原件身份

| 文件 | SHA256 | Git blob |
| --- | --- | --- |
| memory_parameters.py | a030cb0dc4d3723376b4d9d43bfe76ab9d66eb5e45bf57147054530b2e018c0f | cf6c5ba48b2afb1ac16d463882aa6a9c5b36cbcd |
| verify_memory.py | 178d9f72de269aae8e3ce4f680b8c7c5554b19cff8bd9cf470ac3a77840d99e4 | b36d8a586b46d5ec0e5b317082849571a395cce2 |
| UPSTREAM_PINS.json | 284e84f83609cceca80522a5da3b125bf6bac6bbfd2db489abe6130516cb61de | e99561d052ebf0f4bb9bff07e484d09c0c84fd90 |
| 上游 stateful_phase_media.py | d51fc56bf1a751773903d93e705996236e54276707ea9c4bfc6c43e784fbf4c8 | 9a26a264533d0eb765922f75cc17b8ec992f230b |

前三文件直接从上述固定 Git 提交再次读取，与本请求已恢复源的 Git blob 相同。上游文件在 UPSTREAM_PINS.json 中以相同字节数 13,022 和 SHA256 绑定，已恢复原件符合该身份。

## 资格梯度属于哪个对象

verify_memory.py 使用固定合成 head 权重序列和合成多模态内容，随后将 projection.weight 改成 linspace(-.04,.04)。报告中的反馈梯度 2.1671e-14 来自该 fixture 的八条 first-emission feedback 到 head1_b 的链。这个检查说明对应计算图存在；它不是自然输入训练 checkpoint 的梯度测量，也不证明实际训练收益。

## 自然 anchor 的解析性质

memory_parameters.py 恢复完整原始 19-block checkpoint，再调用 zero_drive_initialization。它保留原 body 参数，增加 U_0=1/16，以及全零的 44+1 projection。

后继输入为 h=tanh(w^T features+b)。令 r 表示反馈坐标，则 dh/dr=(1-h²) w_r。在初始 w=b=0 时，这个导数严格为零；因此仅经由生成反馈、projection、未来物理状态回到 head 的路径在 anchor 为零。

同时 dh/dw=features，U_0 又非零，所以梯度可先更新 projection。head 仍有直接终端路径，不能推断整个 head 或整个 NDU 的梯度均为零。projection 更新后反馈路径可能开启，是否达到有用量级与任务收益必须由保留的完整梯度、后继实际状态和实际 codec 分数检验。

这是明确的兼容初始化性质，不是发现了 detach 缺陷。现有冻结八候选流程应按原协议执行并完整保留结果；后续迭代训练或初始化对照需新协议，不能在看见结果后改写当前资格。

## 尚待观察

原 prepare 产物中的 projection 与 body 梯度、六个更新的参数变化、train/eval 的 actual/soft 分歧，以及真实反馈打乱/冻结对照，才是验证这一机制的后续证据。本审计没有把上述待观察项写成已执行。
