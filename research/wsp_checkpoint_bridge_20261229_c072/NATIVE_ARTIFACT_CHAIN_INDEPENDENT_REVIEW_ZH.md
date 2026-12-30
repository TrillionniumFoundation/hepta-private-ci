# 真实 checkpoint 原生工件链：独立审查

根审查读取全部 transport driver、冻结协议、实际JSON-RPC回复及source binding，并校验交付manifest的21个文件（123,136 B，不含manifest本身）。该审查不重跑原生工件资格，不增加模型前向或样本。

## 绑定与实际执行

- 交付manifest SHA：`f9b83c0fc268f870165b2890e0b7414dbd016fe6747fcb4be19aeba992b33e5f`。
- 原结果SHA：`163fb8a98d5c51f2d20176f5780db2712ed3455914e511a99d677f9783f15662`。
- driver SHA：`dd77cee4d5a83ba735265679d5e7e5b551ec91940ca65fbaf5113bf2659e6d17`。
- 协议SHA：`8deb43a424808fd11a9d4f3240a3aaf5ba7a27f4c5d4252b3039b9214319bb56`。

driver在启动前核对既有binary、config、输入与私有请求的摘要，使用原workspace/state，检查没有另一个进程占用相同config。实际子进程加载的`/proc/<pid>/exe`也核对同一binary SHA。初始化后从真实tools/list检查两个原生接口，再依次执行固定负控、patch、restore。正常EOF退出，exit 0，未发送终止信号。

Python负责私有输入暂存、JSON-RPC传输和只读比较；真正candidate与restored路径来自Rust原生API的回执。driver没有把Python自行写出的候选或逆文件替换成原生API结果。

## 三个关键结果

1. **旧字节负控。** 仅将第0元素expected bytes的第0字节最低位翻转。真实回执为`isError=true`和预定的`tensor element 0 does not match its exact expected bytes`。源码要求源SHA及工件目录名集合不变；其他错误不能算通过。
2. **精确patch。** 768项修改都来自原24臂已冻结的无保护直接候选。Rust生成文件的全SHA为`39f85685dbdbcc33a4468b330828cdf8a3be81d2176863bc9c752111f4698a68`，与原科学候选相同。总长9,988 B，3,022字节发生变化；A3区段之外保持原字节，每项替换也逐个核对。
3. **精确restore。** 使用patch真实返回的artifact ID，Rust生成另一份文件。其全SHA为`94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`，driver还比较全部9,988字节与原child相等。candidate及源保持不变。

根审查重新解析两份原生JSON-RPC回执，核对schema、kind、文件长度、全SHA、改变字节数与scope字段，均与主结果一致。操作后的7个独立file_info核对包括binary、config、暂存源、candidate、restored及Pocket4两份原文件。两份工件均明确`behavior_evaluated=false`、`production_eligible=false`。

## 版本与质量边界

实际完整binary来自旧Runtime提交`2d6af0fc259986e2a048c1fc783b800fe987805f`，不是本轮正在跑完整CI的`0d1ca654`。其artifact/tensor两个组件与新源逐字节相同；原构建回执绑定该旧binary，当前又校验实际加载身份。这足以解释本次运行版本，不能继承新版本全部测试或FirstPassageMass guard资格。

本次完成一次原生文件编辑、一次原生逆恢复和一个确切的拒绝控制。restore是声明工件验证流程中的步骤；没有在这里执行新的模型质量判定、真实NDU回归拒绝、生产事务崩溃恢复或HIA全栈规划。候选的质量证据可通过同一全SHA接到原冻结消融与Torch缓存复核，不能增加新的质量测量计数。

原Mac controller的平台拒绝包保持不变。成功来自已有Linux stdio入口和原配置，没有修改平台guard、allowlist或生产服务。实际内部wall约0.906513秒；进程RSS与声明外层资源见原报告，不将子进程最大RSS当成整个cgroup峰值。

**结论：真实checkpoint的Rust原生patch、字节拒绝及精确restore已验证；完整HIA WSP决策、全策略评价和新市场NDU目标仍分别需要原始执行证据。**

原始材料见 [Linux原生工件包](native_linux_checkpoint_artifact_chain/README_ZH.md)；此前平台拒绝见 [原包](native_checkpoint_artifact_chain/README_ZH.md)。
