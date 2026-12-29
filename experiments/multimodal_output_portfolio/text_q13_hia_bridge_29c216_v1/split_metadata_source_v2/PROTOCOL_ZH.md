# 全24角色批的有界纯元数据物化

本包只把已经成功保存并完整独立读回的旧 six-case extraction 转换为两个角色的 workload。原 mixed proof 的 UNKNOWN 不改；没有新 Core、VM、native、codec、模型、量化、target 或 H 调用。两新 Core 沿已冻结 split-constants v2 原字继承，不能通过本次 metadata success 宣称机器证明成功。

## 固定输入

输入是 ROG 原 first_extraction_v1.original.zip，4,700,812 B / 5bc800337f8894433124a50cc7606e70302184b96d187a43b985f649899018d6，以及351,307 B / d6e6378d69a26287f8aa205e7303bcadf3796fb6f5bd00e99eb765504ab9465f 的原 receipt。源内完整保存该次 request/START/status/logs，job1a2b99378ec-49c7-1715、392/0原流；检查该normal、receipt、source前后及2451成员全SHA/CRC/EOF。内含原2408成员Q13档也全量streaming读核，不重新执行其检查器或量化程序。

每个752 class 的完整旧RETURN先按pin取得，核原RETURN→CHECKS绑定，再与原 COMPOSITION_MAP 和24个workload逐词对照。新结果只改变function名与role/batch/local字段，保存参数、expected、source pin、expected_from、五条边、global_case都保持。两角色首188项须与已经交根的 frozen first_workloads 原字相同。

## 透明录制与固定调用数

沿原 compose_io.Store 完整原字复用：每次请求先保存，函数完整返回先保存，之后检查返回中的checks；异常原字和失败前缀保留，无自动重试。

固定成功路径是1次完整输入准入、752次类映射、24次batch序列化，共777个metadata request、777个完整return、0exception。并非777次科学或native调用。每次准入有8个检查，类映射14个，batch14个；Store每次另有1个returned_checks_present，总数9+752×15+24×15+6=11655。最终6个检查覆盖全部4512旧global id、24批、752类、3760边、777调用和748/4的原alpha分布。

新MAP按global_case排序，但每行显式给出role/batch/local。sum=3760项=20×188，affine=752项=4×188。未来actual reader不能用batch*188+local反推global_case；必须按MAP join真实返回。预存expected和本次复制返回均不是正式HIA返回。

## 类型、域门和正式机器层

call_domain.py是split-constants v2逐字副本。提交前强制sum mode=False，f1任意u64；affine mode=True且f1恰为21203或32768；其它alpha直接拒绝，不修改为默认值。bool不能冒充整数。MAP所有u64是十进制字符串，wire沿既有hepta.hia.agent.workload.v1，以Python原字/base64传递，禁止JS Number往返。

每批188case、zero warmup、one repetition；单case至多256B、wire至多48444B、base64至多64592B，仍在原接口门内。两Core的官方 all-input proof 不因外部调用域门而缩小。所有24context/4512实际HIA调用仍由根另办。

## 资源、收尾与一次性

单进程原预算不变：1CPU quota、nice15、AS512MiB、CPU soft55/hard60秒、metadata工作55秒、整个进程wall70秒、normal90秒。原Store输出60MiB（含4MiB保全余量）、外层raw64MiB/3072文件、单文件8MiB、ZIP25MiB。新固定目录create-only，固定key无自动重试，初始可用盘至少128MiB。预算是上限，不是运行成功保证。

SOURCE_BEFORE、完整源副本、ROOT_BINDING、全部request/return/check/异常、完整source archives、原新MAP和workloads、SOURCE_AFTER、PROCESS及完整ZIP被保留。正常或异常都先保留已产生前缀，再做完整归档；失败不会写成成功。最终receipt须同时满足body成功、无晚期错误、全部归档SHA/CRC/EOF。archive/CPU/AS/wall不足即真实失败，不自动加大预算。

作者仅AST/compile及文件身份/差分检查，未导入或执行本转换器。两新Core/first-workload包独立冻结，不能回写；本包另MF与新远端root/key。
