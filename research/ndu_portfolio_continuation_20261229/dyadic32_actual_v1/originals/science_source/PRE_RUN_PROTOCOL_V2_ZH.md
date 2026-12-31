# Dyadic 端点表示桥：固定 24 + 8 资格协议 V2

状态：SOURCE_ONLY。本文预声明未来调用；作者阶段不导入候选、不构造 fixture、不执行量化、原后端、AST、数值实验或模型。旧 V1 未执行且完整源码未恢复，本 V2 是明确的新资格包。

## 1. 科学对象与输入身份

使用 General 新冻结的完整 core V3（29 payload + 4 controls），freeze SHA256 为 d27b75c2346d89140c522f596b31ca39a8f067bde57b07e0b7d3337cdfb847d9。V3 仅重建恢复元数据，namespace 仍为 dyadic_endpoint_v1；10 个运行/fixture Python 与 core V2 保持原字节，包括该版 initializer。旧 V2 有三份完整元数据未恢复，保留其身份与缺口，不声称 V2 全包恢复。ROOT 对 V3 元数据及本资格的独审与具体 RUN 门另行完成。

固定原 fixtures 的 8 个功能输入和 16 个拒绝输入，不新增样本、不按结果改参数。函数 positive_cases/rejection_cases 的实际名称以冻结源码接线为准；两个工厂各调用一次。每例只有一次 quantizer 调用，不重试。R15 使用原预到期配置；R16 使用原 limit=1 配置。运行前先保存全部 24 份输入二进制及其完整 SHA、字节数、例名和参数覆盖，然后才允许第一例候选。

输入二进制明确区分 tuple/list、bool/int、Fraction、bytes 和名义 dataclass；大整数以有界大端原位值保存，opaque 原 bytes 独立保存。R13 的超宽分母完整留存；R14 的 1,048,577 bytes opaque 输入放在独立输入文件，禁止 hex 塞入控制 JSON。不会用占位 SHA 冒充实际输入。

## 2. 固定顺序与调用预算

先完成全部 24 候选及原返回/异常保存，随后写 CANDIDATE_SEAL.json，封存输入与每个 candidate 原件的实际 byte/SHA。候选阶段失败或意外返回立即停止后续科学调用，尽可能保留当前原件及 primary，不借继续运行获得通过。

只有完整封存且 8 return + 16 expected refusal 后才加载本资格独立 checker 并进行 8 次原 joint contract.validate；每次 validate 后调用同一 Work 的 finish 一次。绝不调用 directional_moments，绝不把 metadata 或独立读取伪称原 backend 数值计算。

重要的模块边界：导入 dyadic_endpoint_v1 原 initializer 会加载 joint backend initializer/core 定义，这是正常来源依赖，不是 postseal 原 validate 调用。报告明确区分 module load 与 function invocation；不得声称 backend module 在 seal 前 absent。仅 q_checker/q_decode/q_semantics/q_anchors 要求 seal 前未加载。

正常上限：24 次 quantizer、8 次原 validate、8 次 Work.finish、16 次独立 wire 解析、8 次语义核对和 8 次固定手锚核对。所有调用事件均带递增序号及 monotonic_ns。任何发生过的调用都留原始工作报告，不把失败尝试计作零。

## 3. 独立核对

候选原始 source/evidence 两串分别保存；每串必须严格小于 512 KiB，这不是一般 36/64 MiB wire 的准入。候选完整返回另存二进制，不以摘要替代。

独立 q_decode/q_semantics/q_anchors 的恢复文本分别具有新恢复身份；旧逐文件 pin 缺失会明确保留，不宣称命中旧 a11c 全包。语义验证不调用 quantizer 的排序、舍入或算术 helper。验证规范 wire、来源绑定、向量和行随机性、重建端点、确定性余数顺序及原手锚。

原 backend validate 必须接受实际结果中的名义 JointDirection，并检查相同维度。新增 wrapper 还直接检查全部三方向容器的 tuple 形状，避免只靠 flatten 相等。后验为零、支持缩减不提供任何正 q_floor；q<=29 不充分保证联合 Rust count-law 可以接收。

手工锚与固定 fixture 均冻结为原文件身份，不用候选生成答案。完整源码/输入前后按字节与名义模块来源核验；P07 超宽源输入不会被改写为较小等值输入。

## 4. 工作量与时间

候选 Work 上限每次 65,536，原 validate Work 上限每次 4,096；每次调用局部 5 秒。包括首次超限尝试的保守总逻辑工作帽为 24×65,537 + 8×4,097 = 1,605,664；这不是 CPU 指令、host 总成本或自然误差估计。独立断言最多 200,000。

32 个局部 5 秒调用的总时间上限为 160 秒；本资格 phase 为 180 秒，包含 admission、输入保留、所有比较及最终 flush。每个科学入口前与保留边界均检查同一个持久 monotonic 截止；SIGALRM 使用专用 BaseException，不会被原候选拒绝捕获当作预期拒绝。

未来运输应另给完整树 240 秒、外层 300 秒，并由 Runtime 绑定真实路线与监督器。资格入口不自行创建子进程。实际全树 ECHILD 由运输回执证明；本源不冒称已观察。

## 5. 资源

固定 Linux/Python 3.12，实际 patch 及解释器 SHA 由最终 RUN 冻结；必须使用 -B。进程 affinity 一 CPU，RLIMIT_AS=512 MiB，RLIMIT_FSIZE=2 MiB，RLIMIT_CORE=0。实际 aggregate/cgroup 未知，不用 AS 或 host 请求替代证明。

输入 snapshot 帽：65,536 nodes、深度 16、大整数 524,352 bits、每个完整 snapshot 2 MiB。R14 原 opaque 与 R13 宽整数仍逐字保存，不因拒绝而省略原件。物理费用、自然条件律误差、校准质量和完整上游真实性保持 null/未核。

## 6. 所有输出与容量

OUTPUT_LIMITS_V2.json 列正常 104 个文件与允许失败残件后的 108 个固定名称。各单件帽之和 35,192,814 bytes，小于科学目录 40 MiB 总帽；manifest 自身包含在 108 名与总字节中。正常文件包括 24 输入、24 candidate JSON、8 完整返回、16 wire、8 backend、8 checks 和 16 个控制文件。

异常额外只允许一个完整意外返回文件、两份意外原 wire 和 FAILURE.json。失败后停止，不会为多个意外返回预留不实容量。每次写入先计文件/字节，再 create-only、flush、fsync、close、原 bytes readback；失败写出的部分字节不退款、不删除。外部 stdout/stderr、压缩容器、运输原件和请求回执不在科学 40 MiB 内，须最终运输另列包含自身的预算。

SCIENCE_MANIFEST 自身字节通过有界固定点记录，self SHA 由 ECHILD 后的独立 collector 提供。JSON 内状态都是 final flush 前观察；最终接受还必须 exit0、无 FAILURE、完整正常名称、外部全树终止及包身份核验，不能只看早期 QUALIFICATION.passed。

## 7. 失败保留

Failure 首次保存原异常对象和 traceback。之后 disarm、exists、诊断格式化、写入、close、print 等都在完整回调内，secondary 不替代 primary。final flush/print 后仍检查持续 deadline；过期不能 exit0。保存失败时不会继续新的科学调用。

异常诊断和 source_after 是 best effort。若同时盘满/流坏/硬终止，不能保证额外 JSON 存在；已写原件仍保留，由最终 collector 如实列缺失及失败。保留失败和未知值，不把未执行或零支持改写成成功。

## 8. 执行前门

此包只交源码审阅。ROOT 入口/IO/预算及 General 独立 wire/语义接线审查完成后，再由 Runtime 生成具体 RUN 与资源/环境、唯一 key、输出位置。没有本轮 actual 授权，也不沿用旧丢失包的 RUN/key。

物化时只把完整 packet 的文件成员写入新的 source root；packet 本身、外部交付 manifest 和运输文件放在该 root 之外。准入拒绝额外源文件。最终 RUN 须逐件绑定全部 payload 和四份顶层控制 metadata，不能因 freeze 不自含其自身 SHA 而漏绑控制文件。core V3 的 ROOT 恢复门原件已纳入 reviews，其他本资格/运输门仍待完成。
