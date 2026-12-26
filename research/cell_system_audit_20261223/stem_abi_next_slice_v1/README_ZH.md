# 共同 stem ABI 与 CJ04 真实 Sequence 下一片

本目录是已读源码上的具体设计和接口审阅，新增 Rust/native/科学执行均为0。两份正文回答七谱系应共用什么控制合同、哪些数值/状态 ABI 仍应分开，以及现有 framework 的具体连接缺口。

核心缺口是实际 Sequence producer 的 RunV1 固定 CJ03，而 Sparse/MEM 固定读集必须来自同一 CJ04 owner。下一片借用原 journal 和真实 worker 执行体，保留完整异构目录、原 file lock/witness、pending/容量、时钟和原结果恢复。宿主完成生产后再固定最终读集并交原 V3 consumer；旧只读 V3 中不能改 anchor 冒充原身份。

主调用链固定797，新CJ05差异固定470。已通过的797 CLI不能资格470或未来共享入口。R1为当时在途参数读者版本；后续源必须按最后完成的R1字节合成。候选实施正在独立目录推进，本文没有把设计当成实现通过。

原包161178字节、11成员、45完整源snapshot，SHA256为e382e07909debe3bcbfd2797f51c7e87395605f0dbad03234aed1be50f9d4403。全部压缩字节已由root取回；Git blob与原归档身份逐项比对。原SOURCE_PINS、DISCOVERY、全部输入、执行回执及旧CALL_PATHS_V1都在包内。V1曾将commit_mem_readback前缀误列入commit_mem；V2用精确函数名修正，正文不受影响。

阅读顺序：STEM_ABI_NEXT_SLICE_ZH.md → CJ04_SEQUENCE_SLICE_ZH.md → SOURCE_PINS_V1.json与CALL_PATHS_V2.json。ROOT_STATIC_REVIEW_V1.json记录root判断及未闭合范围。可配置接口、默认产品配置、数值正确性、任务收益和RSI分别验证。
