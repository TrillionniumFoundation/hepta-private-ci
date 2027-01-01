# Typed-owner 固定 64 例：实际结果

原研究 schema 的一次有界资格已完成，64 次 API 全部符合独立冻结的字面预期：20 个完整返回、44 个指定 SchemaError，0 意外异常、0 不匹配。此次执行没有访问生产 owner、真实 CAS、模型或云平台，也没有改变活动 field。

## 实际覆盖

- 12 个工件角色全部进入版本绑定；其中9种合法声明变化产生不同绑定，3个冻结 gate/patch 角色的错误身份被拒绝。
- generation 类型、缺失或部分 patch、Q24/F32 合同混淆、重复键、浮点/NaN、整数溢出、深度/节点/字节上限按各自错误码拒绝。
- lease、fence、durable intent、pending、过期和已观察请求的关系符合原协议；未知请求仅允许原身份只读恢复。
- 陈旧 snapshot、错误 successor/permit/witness/Outcome 被拒绝；回滚使用新 generation，并引用 retained payload 和相符的证据主体。
- 原声明、clock 和8个源文件前后身份未变。61份记录均为明示 TEST_ONLY；20个返回中的 authority、durability、dispatch、publication 与 adoption 权限字段全部为 false。

## 完整结果与成本

完整原 stdout 为71950 B，SHA256 c2d3ac417299f6d5a9a8597785025014cebeb4fe1dda7c6b1dfe4f4fe035699a。外层原回执3868 B，SHA256 0967eab9d5df3cfd75467c15f24c6a22f8b1070b81545fba1b01a72f98bbb513。stderr为0字节，原子进程正常退出0，未重试。Root另对原存记录完成275项核对，未重执行API。

唯一资格子进程由外层wait4收取完整终态：用户CPU0.265912秒、系统CPU0.015735秒，合计0.281647秒；峰值RSS12912 KiB；从fork至reap的wall为0.3008386129995415秒。此成本包含子进程导入、调用、源后检、JSON序列化与stdout，不含先前研究、准备、外层工件写入或Git/Library运输。全研究工作流成本并未因这一个完整子进程成本而变成已知。

## 对剩余工程的影响

这项结果闭合冻结研究 schema 的64例资格；它证明所列声明关系的检查行为，未部署真实授权、持久日志或跨主机原子提交。当前生产主线仍以Q24 drive/prediction和至多16动作描述接口，原F32研究为hidden128及50304完整词表，仍需独立端口和实际算术/生命周期接线。

本次 core 保持原20534 B/SHA9e0cf74a6fb1a800cc4612acc250328ac171b9c177cb19d6e04b7f213b38e149；它绑定固定12球共用W1的V1，未暗中扩为每Cell不同patch或可变N。后续版本按各自合同验证。
