# P524　声明首版身份后重跑 P522

**[已验证]** P522 预运行完成并冻结 owner522.json。实跑第一个 Rust 读回进程返回失败。相同结构的固定随机数据复现 Invalid("release context digest")。原库 [manifest.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1a1c3c6a11c78e446591c1f05c035525f309c920/trillionnium/crates/trnm-data-availability/src/cell/manifest.rs) 要求 TCR1 的五个上下文摘要均非零。P522 的首版上下文使用了 32 个零字节。不得用该轮清单认定成功。

**[已实现]** 在实验适配程序里将 origin 设为同一模型族、无更早版本、版本 1 这三项的规范 JSON 摘要。原始祖先列表在首版仍为空，第二版声明上一个 TMR1。这个约定只用于此实验，未改变 Chain 原库和已有协议，也没有赋予选版权限。修正后相同结构的合成用例完成两次写入和一次只读回退。另改正 P522 失败回执沿用的旧 schema 名。附带记录保留原始失败标签和行号。

**[理论可行]** [前一方案](../work522/PLAN522.md) 的训练、比较和验收规则不变，重新独立准备根、冻结、再训练、执行原库并验证。每一阶段都读回六件正文，核对三次新读者和两次保留读者预测。脚本输出不得包含模型原值。此前临时环境缺少动态库的问题已在独立目录中通过核对安装记录和只读挂载处理，未改原安装。
