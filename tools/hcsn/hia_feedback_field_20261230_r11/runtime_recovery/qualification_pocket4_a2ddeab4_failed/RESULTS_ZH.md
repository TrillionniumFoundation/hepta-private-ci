# 最小 hex 修复后的唯一资格：格式通过，完整测试编译失败

固定085066ac，资格源码SHA a2ddeab4…；pocket4唯一job `1a2cd80035a-13a23-5654` 已正式failed/exit1，输出完整持久，未取消或超时。原e2830d13失败独立保留，未重派。

标准库格式检查真实编译和执行通过：256个字节、半字节独立参考、逐两字符逆读及32字节全零/全255两边界。原LowerHex编译错误未再出现。随后Cargo --all-targets进入lib test，报三个 `include_bytes!(concat!(env!("CARGO_MANIFEST_DIR"), literal))` 原夹具缺失；同一编译日志还出现51072字节分配失败并以SIGABRT终止。不能把它仅归因于源码错误或仅归因于内存，两个事实都保留。

缺失路径均位于tests/fixtures/hia_release_terminal_component：receipt.original.json、replay-receipt.original.json、proof.original.json。三件已能从原hepta-runtime@ee6104c5008e589a57405c9857360b9ac10e8391只读取得；其Git blob为9ef866c23668ff670739526d4a1c1790087d1fab、fcdae89ca143b1ec3b2e24ee91033e5b52e503f2、c19e53030a67e49514389c182c75534e548d3a16。原测试固定7041/7042/3672字节与SHA。当前922成员清单只是当时冻结的物化集合，已被这次实际编译证明不含完整编译依赖。不能造文件或删测试补过；后继须独立修订完整依赖清单并声明资源合同。

## 实际成本与回收

一次新准备在0.3473557900288142秒内通过，复制922文件，旧RAW6及旧源不变；实际CPU1、512MiB、起始821784801280字节可用盘。准备0编译。

本资格实际2个工具版本命令、1格式编译/1格式执行、1Cargo check，0Clippy、0nextest list、0fixture run。原36功能门尚未执行。编译墙时116.19181701203343秒，用户/系统CPU98.62783/10.241114秒；含归档总117.81571369798621秒。父最大RSS126512KiB，累计子最大RSS2836080KiB，不是聚合cgroup峰值。

实际cgroup4GiB、单CPU1，命令AS3840MiB，父软AS256MiB；全部保持原预算。5个子进程均确认wait/reap与组缺席，实际握手PDEATHSIG=9。922源前后聚合SHA b577da2368060fa0fa0052de98fd6261e13194c4e1d8748d1a1047bd9900ccda一致，修订输入/资格源后检一致。0部署、0活JobRecord读取、0HIA重放。

## 原件与公开副本

原ZIP20020字节，SHA256 cc725cf06ec64931b593ed2bd005baf592ed9a55c1601e86f0f1bcf98d169a4f，14成员逐一核验，私人原件保存于原运行时与个人Library。公开副本仅替换provider home前缀，完整日志和原COLLECTION均保留。公开ZIP 21183字节，SHA256 42c1ec064d98651d9551a7bac0fc633e0671eaee53edee13686493f1c1dec47c；两套身份在PUBLICATION_MANIFEST中明确区分。

此次不增加预算、不重派相同key、不将原UNKNOWN升级为终态。后续独立源/资源修订必须先冻结；本失败永远保留。
