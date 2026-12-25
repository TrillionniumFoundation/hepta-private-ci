# 固定 baseline forward 复用组合源码

本目录只拼接已冻结 core_revision_02、parent_review_v1、父端失败收尾 parent_revision_02 与原 staged 124 件冻结中的不变依赖。SOURCE_FILE_MAP.json 给出全部 89 件直接复制原件的完整路径/字节/SHA；原 SOURCE_BINDINGS.json、RUNTIME.json、24 项机械映射与8项严格映射均保持原字节。没有新 owner、通用执行框架或模型选择器。

## 入口与顺序

1. 由 Root 在本组合 MANIFEST 全部文件身份上实际执行原 strict_endpoint_boundaries.py：70 原项 +18 staged 项 +27 cache 项 =115。cache_primary_survives_close 包含真实父端关闭失败保留路径；名称集合未改变。原70/88历史收据不能代替这次资格。
2. 全115结果及实际 H0/完整输出/双EOF收据与既有真实 strict S2 receipt 齐备后，Root 执行 assemble_reuse.py。它复用原 assemble_strict_endpoint.py 的有界字节/AST helper；所有已核 helper 字节直接 compile，不二次读取不同字节。精确32机械源仍全部读取核等；完整依赖已在组合包中，因此不重复读取同一旧 base 源。
3. Root 使用既有 prepare_identity.py 作 metadata-only 冻结，再进行真实正常 Git ref 全内容/blob 核验、receipt、prelaunch，最后才唯一派发科学比较。REQUESTS_NOT_RUN.json 仅是请求模板，不是实际执行收据。

## 科学不变量

固定三 seed、每 seed 八个 k 槽及 k-major/seed顺序不变。首个完整五门通过后后续槽 not_run_after_first_accept；科学失败、未完成与未运行不混并。训练域512行，来源/模型/teacher/字节/数值模式严格绑定；无新梯度、LP、外部测试选择或 CE cache。

每 seed 的第一个完整闭合 trial 产生 baseline 来源；可以是科学拒绝，但不得是未完成或尾部恢复失败。512行/16卷/34来源文件及21角色、RNG、固定方法状态全部闭合才 ready。以后 baseline 只读取该来源的26物理数组和141节点，复制独立数组后以原顺序重算 law、cheap 与必要CE；candidate 和每 trial 的10个 witnesses 仍实际执行。每行171952物理字节；父端每卷检查37个NPY成员。

接受仍要求原 root CE 严格增、平均质量不减、平均pixel误差不增、quarter Armijo、实际整数q+期望路径MAC不增全部成立。cheap 拒绝的两CE门保持 None/not_evaluated。路径MAC指标与实际评价forward账本分别保留。

## 完整历史比较

必须与原成功 staged H 1a2a70903b1-d253-199f6 的16实际 trial 全部对照：8192行cheap与所有负项、1536行CE、三次完整root区间、全部字值/角色/节点、三选点7103/k4、8207/k5、9301/k4。306固定历史输入两遍612完整读共2739313490 B，原4 GiB读取cap不变。

若同16 trial等价成立，静态计数预测新forward为9888调用/3736864 Dense/6290280448 MAC；该预测不是已观测结果。旧16544调用/6292768 Dense/10592931840 MAC保持历史账。真实wall/CPU由新运行记录，不预先宣称加速。新reverse0，上游4608仍计账。

## 失败、恢复与预算

core r2 的消费前字节预留、实际返回字节、trace sentinel 和主错/cleanup分账不改。父端修订分别尝试所有关闭与进度保存，原主错不被收尾异常替换；无主错时首个cleanup仍导致失败。最终完整库存使用实际集合，不使用过时硬编码数量。

libc10 恢复只消费已实际H0的显式 RUNTIME_RECOVERY：旧SHA/版本/路径保持，旧nlink3历史保留，新 inode/nlink1精确核验；没有1或3的通配、monkeypatch或人造硬链。

资格120s/512MiB/CPU100，100s合作截止；装配120s/512MiB/CPU100，105s合作截止、512读/32MiB读预约/8MiB输出、起始64MiB与保留32MiB；元数据180s/512MiB/CPU100。科学保持3000s/2GiB/CPU200，child2400s/owner2640s/final2990s、4GiB输出、起始6GiB/保留256MiB。当前均未执行。

115资格之后，本代理等待 Root 真实结果，不自行派发或重放。
