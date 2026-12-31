# 同事件联合矩的 HIA 原生实际验证

固定 Hepta a2bc7dd6d479ca667098b83bc4c9fcce87e92580 的直接 x86-64 后端已实际执行本目录算子。唯一 owner/worker 均 exit 0；28/28 项通过：16 个合法联合分布、10 个 Core 拒绝、2 个 borrowed ABI 拒绝。root 再独立对接全部保存行、纸面期望、完整缓冲区、源码前后身份和执行原件。

输入是四个同事件联合原子、四模态分配及原子相关费用。先合成每个原子的总 payoff 再平方，保留所有模态及随机费用的交叉项。该程序计算 T、M1、M2 和 V，不把随机选择一个模态当作同时输出的组合。

`joint_moments.hia` 是实际资格运行使用的原始源；`JOINT_MOMENT_CONTRACT.json` 保留执行前原契约，SOURCE_ONLY 是其原始冻结状态。实际状态以 OWNER_RESULT、WORKER_RESULT、ROWS 和 ROOT_ACTUAL_REVIEW 为准。

完整包 `COMPLETE_EXECUTION_PACKET.json` 保留 63 个原始成员（27 源文件、28 执行产物、8 请求/响应/范围记录），含资格程序、全部源码 pins、Core、目标文件、ELF、机器码、原始初始/终态响应及独立纸面审阅。文本按原 UTF-8 保存，二进制按 base64 保存，每个成员附字节数及 SHA256。

原始同一 exec 初始响应是 running/session 55779，下一响应为 exit 0；这是一条执行。封包时一次元数据键错误发生在复制前，失败原件仍保留，随后只修复收集器，没有重跑科学算例。

本次证明有限输入及受控存活缓冲区下的实际行为。offset 1/3 是保存的布局，未保存实际 pointer mod8；没有据此宣称任意地址对齐测试。风险平方根、H 逆、q/ell 梯度和真实模型生成仍由后续独立任务处理。旧远端 UNKNOWN 请求未被重派。

完整 ZIP 同步保存 Library：ndu_r380_hia_joint_moments_actual_complete.zip；240907 B，SHA256 60a2cae60667d6327666ef0bad2d68b65675b37b8967e9676701baabe97aed9c。
