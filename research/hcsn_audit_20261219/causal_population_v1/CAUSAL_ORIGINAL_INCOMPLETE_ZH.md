# 因果两 cell 原型：首次运行中断记录

**唯一首次运行退出码1，26项检查中20项通过、6项失败。完整网络资格尚未完成。** 冻结源码为 `dbb7e37b9f9d88f5b59db426a6543c7a05cb170a`，全部十个冻结成员及controller身份前后不变。

## 实际失败与已完成工作

记录helper要求artifact路径为小写标识符，driver直接把矩阵方向名W拼入文件名。进入W方向时，保存输入阶段抛出 `ValueError: Artifact name must be lowercase identifiers`，在该方向的科学函数调用之前停止。

实际完成5次network forward（基准和channels方向的两对FD）、2次network reverse（完整与遗漏反馈），其输入、输出、基准目标、通道方向FD、逐调用时间均已保存。6个失败项是panel异常及5个未达到最终预期的调用计数；剩余W/Z/H/beta/u/x0/b0差分、JVP、持续状态、因果/退化等控制尚未运行。不能把已有20项通过解释为整网通过。

本次操作性缺陷也说明两份静态审阅漏掉了artifact命名契约；保留原审阅和实际失败，不将其改写成执行成功。后续只修记录命名，逐字核对这7个成功调用后加载原结果，继续未执行部分；数学核心、方向、阈值均保持原定义，不覆盖本目录或重复已完成科学调用。

## 原件与成本

[完整原归档](causal_population_original_incomplete_v1.tar.gz)共58成员，包含57个原文件、15个NPZ及成员表，324,989字节，SHA256 `91f976b297dca473de220af24df3c3efe74e3f8749ea474318c621d1bd7316b3`。

[summary.json](summary.json)保存原26项检查及完整traceback；[controller_receipt.json](controller_receipt.json)保存原退出、身份和资源；[CAUSAL_ORIGINAL_MEMBERS_V1.json](CAUSAL_ORIGINAL_MEMBERS_V1.json)列出全部原件大小和SHA256。

controller wall 0.4676112290秒，子进程user/system CPU 0.374128/0.065647秒，峰值RSS29,954,048字节；stdout239字节、stderr0字节。科学程序含summary wall0.2913488190秒；summary前wall0.2907981300秒，I/O0.2162643650秒，显式科学调用0.0499441430秒（forward0.0439303870、reverse0.0060137560）。各层计时重叠，不相加。无超时、无自动重试。
