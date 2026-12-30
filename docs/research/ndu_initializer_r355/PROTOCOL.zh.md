# R355 固定方向初值实验：源冻结与执行接纳

不可变源包 `5395a33b4b67e934b01720ce2a1c0bebe5a0a099`（480,154 B / SHA256 `163e65e61587c20f15c04ab0255f9343aa62440f989515400eda123c24cc7c2b`）形成并完成逐件审阅后才执行。此前原 16 个科学模块及原冻结文件共 17 件逐字相同；新 driver、owner、固定菜单和路径另行冻结。

## 预先固定的比较

- image / speech 各 4 个步长：1、1/4、1/16、1/64。
- 每个步长各做正、反两个原保存梯度方向；共 16 次，均从原保存初值出发，不串行更新。
- 原模型主体和 checkpoint 固定；复用原保存梯度，不重做旧基线前向，不新增 backward。
- 固定预算：16 model F、16 initializer F、16 NDU F、1,280 标量二分迭代、176 主体 Linear 与 16 initializer functional Linear。
- 不按新结果挑选候选，不更新生产权重，不作为 holdout 或四模态联合分布实验。

## 计算环境的实际比较

已优先通过正常 HeptaRuntime Colab 路径执行仅环境观察的任务。ENVIRONMENT.colab.original.json 是原 903 字节产物，实际 Python 3.13.18 / Torch 2.14.1+cpu / NumPy 2.4.6，与原 R354 的 3.12.3 / 2.9.1+cpu / 2.3.5 不同。

本组严格比较因而使用 ROG 原匹配解释器。不是“云算力不可用”的结论，也未改旧数值资格。云端探测 model F / backward / NDU 都为 0；收集完成后正常释放返回 RELEASE_PENDING / FIXED_RUNTIME_NOT_FOUND，释放尚未确认。

Root 执行前接纳原件另保存在 blob `92046ecb1f579f29fa9525f914f4aa4bf13be42e`。ROOT_ADMISSION.json 是其同对象结构化副本；不把本次普通分支提交时间写成源冻结时间。

## 私有原件

精确请求和输入来源已存 Library：`R355_Initializer_Fixed_Steps_Source.private.tar.gz`，file id `libfile_fde3_f-a7756140267c8191a5c8d8f32529b534_8da960a3c0b48191a74898256d846263`。媒体、权重和完整张量按私有原件保存；普通研究文件保留代码、边界和可复核 pin。
