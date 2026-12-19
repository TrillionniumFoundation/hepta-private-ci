# Terminal-table V2 双 crate 工程门独立窄审

结论：PASS_STATIC_FOR_ROOT_SINGLE_ENGINEERING_EVENT；本次范围没有发现剩余静态阻断。
这是候选工程门审查，不是 Rust 测试成功、post-fmt 字节已测试或生产授权。

## 实际阅读与身份

完整阅读 helper f004129a8b99afd5eaf2db4756a3f0481f1fc0fb（381行）、
workflow 5865a34a4ae89552e0b9fb49d3fb5d19018c8f0d（114行）、
RUN 29ca5dbb9433766da75ed521ef9f0d7522e25ca0（455行）和协议431193f943928534f81b915215eaef32de4904b6（78行）。
实际阅读并机械核对差分582e7271a80200143313ea031ea33ea9c8e1602f；
以旧 f82787d0c609ebbf5fd15303cb048733e450fb0a / de536a9ac21a437b1c61eafa5418226b9067b074 为原文，
18项 helper 替换与6项 workflow 替换逐处匹配声明次数，重放后逐字等于最终原件。
absent、cleanup、run、git、snapshot、retain_numeric 六个完整函数原文逐字不变。
独立计算 helper/workflow 实际 UTF-8 bytes 与 SHA256，完全匹配 RUN 两个工程针。

## 身份、输入与新旧范围

固定测试源8c4bc467385f24206fce64d2c05f9e4b4758f16b、tree14ce29df470d5c07352d0cdb875ffe1744d0fd5b、
base2bc2d45fb1d138c76a51160e2e8d8b911242f66b，工程事件 SHA 另行现场核对。
RUN 的64个 path 唯一、合1,067,611 B；26个不同 Rust 变动全部在针表中。
将完整 tuple 按 path 对比旧57针：48相同、9更新、7新增，和作者声明一致。
本审读取的是全部身份 tuple，没有重新逐件获取64份 Rust/配置原文；作者源读取和 compare 原件由其独立交付。
没有把 API 300项截断响应当完整 diff；现场完整 NUL diff、exact26 Rust、全部 formatter owner 检查继续存在。
完整 .cargo/codex-rs/docs/modules/scripts sparse 和两项 MODULES 编译输入保留；没有伪造缩小 workspace。
新目录、RUN 路径、workflow、concurrency group 独立；旧 numeric、observed-owner、cache 原门和历史结果不改。

## 资源与执行原件

真实命令仍为 just test --locked -p Bellman -p Agentd --success-output immediate，然后 scoped just fix，再 just fmt --base 原base。
test失败不进入后处理；fix非零可保留实际补丁后尝试fmt，最终要求两者零；fix/fmt后无重测。
固定工具链、拒继承覆盖、显式 RUSTC、独立 Cargo/target/tmp、单线程配置、正常 Git 隐式并行关闭不变。
45分钟job、36分钟step、2040秒命令窗、test1200/fix600/fmt120、cleanup2、finally90均未扩大。
2040只是命令准入/等待窗；无物理 memory/cgroup 或 aggregate CPU 上限主张，硬取消仍可能无最终artifact。
每命令原 stdout/stderr、returncode、超时、owned group 状态、清理错误继续保存；未证实 group_absent 时不再启动命令。
测试前、后、fix后、fmt后和final保存原文/后像/完整binary patch，范围外或untracked变更拒绝。
postprocessed_content_tested固定false；后处理产物需ROOT读实际差分，不能继承测试身份。

## 收件门与限定

JUnit 仍取真实 workspace/codex-rs/target/nextest/local/junit.xml，测试前要求不存在。
所有报告case不得 failure/error/skipped；Bellman68是事前期望，Agentd实际总数不预填。
14个Bellman必要leaf和3个Agentd必要leaf按binary classname各唯一匹配，保留原name/classname。
三条Agentd leaf要求在helper中明确；本审未重读其Rust实现，不把fixture内部扩展虚增为额外测试数。
nextest原重试策略不变；最终通过不等于每次尝试均成功，原XML/日志仍需实际接收。
同一test日志只提取6条原numeric JSON与input SHA/精确位置，不重跑严格区间，也不替生产授权填写结果。
本审仅做原文阅读、JSON数据核对、文本差分和身份运算；未执行候选/AST/import、Rust或H，未写ref。
最终放行还要求ROOT实际唯一事件、原平台终态、完整artifact成员CRC/SHA、命令与JUnit及后处理差分验收。
