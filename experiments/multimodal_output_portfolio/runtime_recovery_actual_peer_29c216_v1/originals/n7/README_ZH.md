# N7 v3 窄 I/O 接口变更与真实两入口零科学验证

此包是代码差异与资格证据，不是 N7 generation/scoring 成功报告。完整233成员源码和executor仍在 ROG 同名任务根 SOURCE.original.zip，900329 B，SHA256 6241bacb7800a5778b501bd78a6f7c786b65c67968c679f513c6f4bbbfafd0bf。

v2 G 的 actual_child 为 null，source入口在有限192文件上限拒绝231成员；原控制归档因64MiB无条件reserve产生22B不完整ZIP。旧 source、once-key、normal和失败原件未改。v3 是新profile、新source及executor manifest、新root/keys；实际源233成员，专门manifest上限256，仅接纳声明schema和固定路径；普通I/O仍单链接。归档改为明确有限ZIP framing reserve，同时每一实际header/body/footer写入独立受原物理cap限制；原inventory和SHA/EOF/CRC verifier仍使用未改vendor。

数值源、所有vendor/dependency、七窗口选择、模型、计费、物理caps和私有目标释放顺序均不变。这不意味着整个接口合同没变。SOURCE_INSTALL_RESULT明确列出4个原source成员变化和1个executor成员变化。

资格作业1a2b8c96b29-49c7-989成功，完整stdout295 B/stderr0 B。真正outer execute_n7和copied child run_n7分别导入自己的manifest/preserve并校验完整233成员；64MiB与16MiB物理cap下测试包通过所有成员SHA/EOF/CRC。257成员拒绝、每次写超cap拒绝均真实通过。原checkpoint/plan/window/CPU28完整public provenance、源前后字节和ROG环境校验通过。科学main未调用，new encoder/model/codec/generate/score/target=0。

T屏障仍有效：joint/Direct精确终态checkpoint、输入策略及推理/评分代码固定，7行新候选真实target-free payload和独立完整读回均成功后才允许原T读取私有目标。T后不得根据真实质量选mask或更改policy。
