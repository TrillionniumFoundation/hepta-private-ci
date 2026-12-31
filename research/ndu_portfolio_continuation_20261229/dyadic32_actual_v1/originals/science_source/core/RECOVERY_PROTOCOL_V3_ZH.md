# Dyadic 核 V3：原代码不变的元数据恢复

状态：SOURCE_ONLY，尚未授予任何候选、后端、资格或科学执行许可。

## 1. 本版为什么存在

工作区第二次重置后，V2 的全部运行代码、固定案例和本版列出的原文已从完整缓存或原件恢复；三项旧元数据的完整原文仍缺失。
本版不重新创作旧元数据，也不把新记录标成原 acce71c7 冻结包已完整恢复。V1 与 V2 的已知身份、旧缺口、0 科学执行事实保留。

## 2. 原字节继承范围

16 份原 V1 payload 按旧 freeze 的 bytes/SHA256 精确继承；V2 新 initializer、VERSION、AUTHOR_SCOPE、BASIS、DEPENDENCY_CLOSURE 也按 ROOT 的完整不可变缓存精确继承。
V2 的旧 freeze/candidate 保存到 history_v2；V1 的 freeze/candidate/partial-recovery 三份原文保留在 history_v1。
四个 dyadic 科学模块、固定 fixtures、四个原 trainable-critic 后端模块和公开 API 均不改。名义 Python 包仍为 dyadic_endpoint_v1 与 joint_mass_trainable_critic_v1。

## 3. 新元数据与旧缺口

SOURCE_GAPS_V3.json 显式列出旧 V1 五项缺失及旧 V2 三项元数据缺失；旧 SHA 只作历史身份，不能替代缺失正文。
AUTHOR_SOURCE_SCOPE_V3.json、SOURCE_FREEZE_V3.json、SOURCE_LOCATIONS_V3.json、SOURCE_CANDIDATE_V3.json、AUTHOR_SOURCE_READBACK_V3.json 均为本次新记录，有各自新身份。
旧 V2 完整 author readback 的 17101 B 原文不可恢复；旧 stdout 摘要不作为替代，也不重造旧通过报告。

## 4. 完整闭包与存储

本版交付一个包含所有 payload 与控制文本的完整不可变 JSON packet；外部 manifest 绑定该 packet 的 bytes/SHA256/Git blob 与逐文件 map。
SOURCE_LOCATIONS_V3 的路径是包内相对路径及拟物化目标，不声称当前工作区已有对应完整文件树。读取或物化时须先核每件原字节身份。
任何原文件缺失、hash 不同或 nominal import 依赖不全都拒绝，不从近似版本、摘要或 shape 兼容替代。

## 5. 保持的资格范围

预声明资格仍为 8 正例、16 拒绝、24 candidate 调用；全部候选持久封存后，才允许 8 次原名义 contract.validate。directional_moments 调用仍为 0。
candidate 预算 65536 primitives、每调用合作 deadline 5 秒，输入 524288 bits、内部 8389696 bits、source wire 37748736 B、evidence wire 67108864 B、upstream wire 1048576 B 均不改。
deadline 不是全部宽输入一定在 5 秒内成功的保证；原任务/数学/费用/天然校准限制全部沿原文保留。

## 6. 后续门

ROOT 独立审本次新恢复记录与原 byte map 后，Natural 可将新的独立资格源码绑定到本 V3 freeze；旧 a11c 资格整包缺失/未执行的事实不变。
实际运行仍须独立资格源审与具体 RUN 门，由 Runtime 唯一执行。本版不建立真实 encoder/HCSN/天然概率校准，不授予 owner 或 decoder 执行权。
execution_authority 为 DENY_ALL；physical_calibration、full_host_cost 与未获得的误差仍为 null。

## 7. 本次操作

仅完整文本读取、UTF-8 bytes/SHA256、JSON 关联、文本依赖和逻辑行数组核验；0 AST、0 fixture、0 import candidate、0 backend validate、0 root、0 provider、0 science、0 ref 更新。
所有新正文先存作者完整缓存，再创建不可变 Git blob；完整 packet 为恢复链的交付对象，不依赖易失本地目录。
