# 52 Rust + 3 Python 最终源码资格与发布

最终完整源码位于分支 research/ndu-shape52-qualified-f607-282018-v1，HEAD 33253e4cf8b514ec2971be195dee1586e09a8f14，tree 5ff42af09d42f1782e186685f272ae8df40e22a7。该树严格等于 f607f1d8464fac190aa1aae909edffc96a949dfd 加 FINAL_MANIFEST.json 的 55 件源码。

正常 TEST 有 454 个唯一 PASS、1 skip；完整 caller 检查和 24 项 Python QA 已完成，随后 FIX、最终 just fmt 与只读 CAPTURE 均 exit 0。没有在 FIX/FMT 后重跑 TEST。首次 TEST/FMT 和依赖恢复的失败保持原记录，最终格式化只使用已绑定离线环境。

源码 676,504 B，39 个新增 Rust 文件、13 个修改 Rust 文件、3 个修改 Python 文件。Root 独立核对 404 项 CAPTURE 字节、差分和读回关系，16 个既有文件与 GitHub 固定基准的原字节一致，39 个新路径在基准中不存在。

实际发布为 36 个提交，合计 +12,908 / −41 行，最大单提交 481 行。每一提交均对 GitHub 实际差分和变更文件全文回读，最终树及 55 个 Git blob 全部核同。中间提交不是单独通过测试的候选。

工具运行时替换曾丢失最初启动响应及 43 份原读取响应；没有重演 CAPTURE。恢复过程从同一原 job、同一 artifact version 重新只读取回数据。ROOT_ACCEPTANCE.json 明确保留此缺口及恢复、原始两块完整 CAPTURE、测试、FIX/FMT 的不可变对象定位。

本资格仅覆盖该固定源码树；后继 89 Rust 候选、全仓语义完成度、云端训练和全模态基础模型收益须另有实际证据。
