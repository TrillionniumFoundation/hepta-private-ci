# 端点量化器 V2：部分原件恢复后的完整源码包

状态：SOURCE_ONLY_AUTHOR_PREPARED_PENDING_ROOT_REVIEW。本次没有 AST、导入、fixture 构造、量化、后端验证、参考求值、模型、原生、媒体、网络、Git 或执行器调用。

## 1. 版本边界

旧 V1 冻结清单列 21 件 payload。本次只有 16 件原 payload 可逐字恢复；另两份旧控制文件 SOURCE_FREEZE_V1.json、SOURCE_CANDIDATE_V1.json 也完整恢复。16 件分别与旧冻结清单及 ROOT 的部分恢复记录核对字节数和 SHA256。

缺失的 5 件是旧 AUTHOR_SOURCE_SCOPE_V1.json、BASIS_IDENTITIES_V1.json、两份 dyadic 理论审阅/冻结控制文件，以及旧 dyadic_endpoint_v1/__init__.py。它们的旧身份仅作为历史缺口保存，未重造旧内容。旧 SOURCE_LOCATIONS_V1.json 也只有 candidate 中的身份，未恢复正文。

本 V2 是一个新源码版本，不是“完整恢复了 V1”。新包入口 __init__.py 明确新写；新 V2 元数据也明确新建。其余 16 件继承 payload 完全不变。旧 freeze/candidate 和 ROOT 恢复记录置于 history_v1，旧文件内部不存在的 /tmp 路径只具有历史意义。

## 2. 可执行源码的最小变化

4 个量化科学模块 contract.py、bounded.py、quantizer.py、wire.py 均保持原字节；fixed_cases.py、8 正/16 拒、手算锚、3 份原实现文档、两篇理论正文、4 个原后端 Python 模块和 ROOT 原后端 freeze 均保持原字节。

唯一新增 Python 文件为 dyadic_endpoint_v1/__init__.py。它从现有原模块导出 Endpoint、EndpointRequest、SourceBinding、QuantizedBridge、BridgeError、BridgeDeadline、quantize_endpoints。没有新增算法、包装函数、调用、隐式资格运行或执行授权。未声称该文件与缺失的 383 字节旧入口等价或同字节。

canonical Python namespace 保持 dyadic_endpoint_v1，因为原 fixture 及原模块内部导入均已冻结。包版本由本 V2 根、全新 freeze/candidate/locations 及后续明确绑定控制，不通过重命名原科学类或修改 nominal type 实现。

## 3. 完整依赖闭包与范围

science_repo 中两个包共有 9 个 Python 模块；再加固定 fixture 共 10 个 Python 文件。所有显式内部 from-import 的目标模块与符号均在本包源码内；所需标准库为 dataclasses、fractions、math、time、hashlib 与原后端保留的 __future__。

导入闭包通过源码文本和声明符号核对，不是 AST 或运行时导入验证。原 joint_mass_trainable_critic_v1/__init__.py 会导入其原 core 定义，因此 4 个原后端文件都保留；本阶段未导入任何包，也未调用 directional_moments。

每个人工源码逻辑组小于 500 行，理论两文合计 454 行。生成元数据与旧控制记录逐件列入 freeze；不把历史控制当成本 V2 可执行源码。

## 4. 资源与后续资格

N,Y<=4、源整数 524288 位、内部整数 8389696 位、q>=1、r>=0、q+r+3<=64、tau=2^-r、候选 65536 原语/5 秒合作期限、源/证据 wire 36/64 MiB、opaque 1 MiB 保持不变。原严格合法输入门不归一化坏输入；支持可缩减，不能凭量化产生原来为零的概率支持。

固定计划仍是 24 次候选先完整封存，再对 8 个成功 backend 调用原 contract.validate；directional_moments 为 0。原始计划没有变成可执行 RUN。本包不包含新 qualifier、supervisor 或运输；Natural 将基于本 V2 重建独立资格版本，ROOT 审源码和实际 RUN 后仅 Runtime 可执行。

DENY_ALL、full_host_cost=None、physical_calibration=None、upstream_error_evidence_verified=None 均保持原合同。Python JointDirection 的 64 位 Fraction 准入不等于 Rust count-law 准入；真实物理端点、自然校准、状态抽象、NDU 递归收益与完整费用仍需各自证据。

## 5. 审阅事实

本次作者检查只证明所列继承字节、文字导入闭包、人工分组与新入口的明确范围；不能替代 ROOT 对 V2 新入口/元数据的独立审阅。两份缺失旧理论控制文件不伪造为“已在本包完整核验”。本包保留理论正文用于重新审阅，不凭缺失审阅文件授予运行或发布权限。

旧 V1 量化资格尚未执行；部分资格源码的恢复情况是独立事项，不并入本 core freeze 或声称其 50 件旧资格已恢复。已有真实实验及 UNKNOWN 状态不受本次源码版本影响。
