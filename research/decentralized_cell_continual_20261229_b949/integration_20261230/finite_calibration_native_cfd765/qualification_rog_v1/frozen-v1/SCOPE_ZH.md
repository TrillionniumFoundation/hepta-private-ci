# 有限计数 crate 的 ROG 资格准备（未派发）

固定待测生产对象为 `4a5424643b5e002ef8f731ffdec821910bcea628`，tree `1bdead691422cacae975e2911d0e16412c71b97d`，唯一父为 cfd765。它只把原研究模块及六个命名测试接入真实 Bellman crate 公共导出；数学、输入域、返回枚举与原断言不改。Statistical 分支仍可能给出半径1，消费方必须检查实际分数。

## 已完成和未完成

本目录是后继执行源码准备，不是运行结果。ROG 原指定 checkout 的 .git/HEAD 和原 supervisor 已真实只读取得：前者仍为50e895，后者10622字节、SHA256 acb21fda4d9f7b9c8bc6ab4ef8d1224dc808c6b61f2ebb364002a450e9841048。随后环境查询 job 1a2cad4ad2a-13a23-2173 在 git cat-file 查询 cfd 对象处10秒超时；保留原stderr，不能从这次查询证明原库包含完整cfd对象或没有隐式promisor fetch。修正的禁止lazy-fetch读取尚未派发。

本地实际检查没有 rustc/cargo/just/cargo-nextest，没有可读 owned cgroup 限制，因此不把本地包装器控制算成原生或ROG结果。H断连期间不新增远端派发。ENVIRONMENT_BINDING_TEMPLATE.json 的空工具身份明确不可执行；必须经真实只读工具和独立源checkout准备，固定8个实际工具字节身份后生成新的真实绑定。历史工具路径不等于现有工具资格。

## 保持的执行边界

复用原10622字节completion_supervisor，真实Linux subreaper、ECHILD与有界终止语义保持。每个阶段是一项独立、唯一、不可自动重试的Runtime请求：CPUQuota100%、memory.max2GiB、单CPU affinity、每进程AS16GiB、540秒阶段树预算、600秒外层预算。原profile和locks不改，不沿用其他CI对象的结果。只有test调用原just test，过滤research_count_confidence::tests::，六项固定函数（14 confidence +8 budget调用情形）；旧unknown native-count测试不执行。编译可能包含旧测试源码，不表示执行旧测试。

全部六项真实通过且原日志/源码身份一致才可以运行同crate just fix；只有fix成功后才可以运行 just fmt --base cfd765。每个阶段沿用同一独立checkout/target，但不能修改其他工作的目录。fix/fmt的原patch及改变后字节保留；改变后源码不继承测试身份，也不再运行测试。任一阶段失败或预算耗尽即保留原件，不扩预算、不换profile、不进行全crate兜底。

## 结果解析

保留stdout和stderr原件。既有ROG实际原日志使用带(序号/总数)的PASS行，CI解析器65518只支持不带序号的格式；本目录named_cases基于其原函数，唯一新增合法格式是完整、连续、固定总数、全程一致的编号PASS。其余唯一run ID、local profile、精确binary与名称集合、完整Summary、slow阈值、失败/重试拒绝、原日志字节/摘要核验保留。不能把历史130项成功算成本模块六项成功。

本目录纯Python控制包括原历史130日志的只读解析、编号乱序/重复/混排/错误总数拒绝、资源绑定拒绝、真实FD字节界、以及后处理对原日志和原前阶段身份的依赖。它们不运行Rust、旧科学作业、模型前向或训练，也不证明iid/自然校准/物理成本/HIA有效性。

## 当前真实缺口

指定ROG原库 `/home/qian-qi/hepta-decentralized-b949-20261229` 仅由此前已成功记录确认为可用仓库，尚无本轮4a542/cfd完整对象检查；不能据目录名称视为源已准备。恢复后只检查精确所需对象，并使用独立目录准备正常Git源码；任何缺失、下载或依赖失败都要保留。当前没有开始六项资格，也没有生成有效的环境绑定或新的编译通过证据。
