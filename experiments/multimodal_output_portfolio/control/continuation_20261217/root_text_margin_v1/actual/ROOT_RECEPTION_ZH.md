# Root-margin 实际执行与 ROOT 收件

正常 H job `1a28d962c9f-774e-7fed`（request digest `f14150577e734718a08a2745b4ca7b4318fdce804fd6ec9ae85454d809aab70e`）实际 succeeded/exit0，未超时、未取消、完整持久日志。原始 start/status/logs 以工具返回文本保存，避免宽整数被重串。

## 已发生的改进与剩余问题

三个 gated 臂均第一轮 COMMIT，后三轮 HOLD；ungated 四轮 COMMIT。第一轮文字 μ 从 0 增到 `4356731/6263400`。joint/static 第二轮起文字增量 `−1/6132`，CE 严格门也未通过；factorized 的 CE 门通过但文字增量为零，原 CE∧四个严格正增量的规则正确保留 HOLD。没有按结果修改门槛。

ROOT 正常读取了 16 proposal、32 representative text 和一份原 decision；另 15 decision 从完整 verification 的原条目按原 canonical JSON 重建，全部与原 manifest 长度/SHA一致。2,302 项纯数据核验证了原字、各 proposal 八个目标文字、报告的 margin/半径整数、400 次求解的 slot/rank 元数据及实际 commit/retained 链。真实 H 读取与重建原件的来源差别在 ROOT 检查中保留。

16 次修正均 applied，8 个初始状态的目标字节均正确；固定根修正不等于全部反馈路径不退化。完整 logits、soft checkpoint 和每条反事实 payload 没有被原运行保存，ROOT 未声称凭 hash 独立重算它们。1,598 项主件核及 60 项臂间方向核是独立的已有数据一致性分析，亦未重跑科学区间。

## 评估与成本

四臂最终 eval 文字 μ 都为 `54839038931/226584758400`。原固定 bank 有一个跨 split 完全相同的文字任务：P07_18 对 P14_03；重复输入/目标/embedding 已另审，不能称独立泛化。八个 eval context 已多次用于研发诊断，后续将单列 7+1 的实际保存质量。factorized 的 eval audio 微降 `−143999/8026189937280000`；训练约束不保证评估逐模态改善。

有限 eval 的 CE 比较为 ungated > factorized > joint/static；joint/static 两向严格门都不通过，不能据此称精确相等。该字段只比较 CE，不证明 ungated 满足被绕过的内容约束，也没有自然总体/部署优势结论。

worker wall `472.7915432462469` 秒，CPU `242.243631` 秒，峰值 RSS `528105472` 字节。ROOT 从已保存 proposal 的计时位读得：16 次整个 repair 的累计 wall 子段 `10.01230241311714` 秒、CPU 子段 `4.880035637000045` 秒；400 次 lstsq 的累计 wall 子段 `0.31404503202065825` 秒、CPU 子段 `0.11861081600007495` 秒。它们已包含在 worker 总量内，不能再相加。这些是原时钟读数的解码，不是新独立基准；与旧 A+B 的墙钟差不能全部归因于 lstsq。

child.stderr 保留 PyTorch 在 checkpoint 边界将 requires_grad tensor 转 scalar 的 440 字节警告；实际退出成功。未以清理警告改写原运行源。

## 保全状态

本次全部保存输出为 490 路径 / 76,191,937 字节。独立无上传数据归档 job `1a28db3d070-774e-817f` 已成功，ZIP 为 12,110,766 字节、SHA256 `adffd3ed75b4535d6e28ec2fd2cdd2fa0f1508fd25d2d04295b571d73007280e`；完整 ROOT 接收仍在进行。这里先发布已验收主件与小原件，不把部分收件写为完整 490 验收。后续完整接收和分层分析另存原件，保留本时点状态。

该实验是冻结 encoder bank 上的 827,123 参数小型条件修复模型；不是端到端基础模型训练，也未建立共享神经参数的全局 NDU 最优性。`deployment_accepted=false` 保留。
