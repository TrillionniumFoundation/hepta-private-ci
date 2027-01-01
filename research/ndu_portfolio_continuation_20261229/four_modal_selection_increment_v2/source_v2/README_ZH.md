# 原 H36 的只读观察与冻结策略家族接口

本目录保留 25 件 V1 原文件、6 件 V2 增量、两次完整源码包及对应审阅。ROOT 已接受源代码；原文件内的 pending/SOURCE_ONLY 字样是当时记录，后续接受见 reviews/ 两份原报告。

当前接口只读捕获原 owner、在调用者给定的同一冻结完整续行策略家族内选择并重放记录。conditional_frozen_family_gap 只在全部输入区间与策略证据有效时成立；global_policy_gap 和 physical_regret_bound 保持 None，执行权限为 DENY_ALL。

V2 另读取原 H36 legacy plan/setup 并调用原 codec/choose。它保留旧 binary64 语义，TAIL 当前剩余值为 None，不将旧 ACTION 区间转换为 P256，不改变原 dispatch、预算、持久 owner 或恢复事务。

目前真实 capture、6 项 ordinary tests、legacy 入口执行均为 0。basis/source_readback 是原字节证据，不是完整可导入运行树；新目标生命周期、自然联合律、全策略覆盖、物理成本与存储准入仍待独立接通。本次发布没有模型、native、科学、ordinary test 或 provider 调用。
