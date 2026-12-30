# ALTER 作者小矩阵复演：独立结果审查

## 结论与原件

作者固定小矩阵 example 已真实完成一次，四组作者判据 p1/p2/ge/fam 及总 ok 均为 true。独立只读核对原 RESULT、stdout、stderr、输出 manifest、执行终态、22 项前后输入身份和实际加载模块，没有发现结果或范围解释阻断。本审查未导入作者/数值库、未重复矩阵求解或运行 example；只对已公开数组和数值记录做一致性复核。

- RESULT：qualification/RESULT.json，15079 B，SHA256 `f966e03c8174d9ab70c8dc8b9525513c9ef6ff459024a7f3582db5608ea1afee`。
- 执行协议：PROTOCOL.json，SHA256 `7c19d2f3be5a12e19409efb9a5e82fb471f228f6f7baf3e6b8f6bac4c2ba61cd`。
- 原作者：lzrbit/ALTER，commit `770e482888011db216801645a3971f4627831254`，MIT。
- 独立公开读回：INDEPENDENT_RESULT_READBACK.json，1761 B，SHA256 `34e3d25e5f77a2a7c924aa84b5ede989400d953af0c827816155d19748f20477`。

EXECUTION_TERMINAL.public.json 的原 session 为 91516，terminal exit 0；终态输出所记 RESULT 的长度和 SHA 与当前文件一致。author_example_executions=1、automatic_retries=0，原 v1 准备版本没有科学运行，修订历史继续保留。

## 原判据与实际误差

|检查量|实际记录|原作者门|
|---|---:|---:|
|BA′ 与独立 dense 解的 Frobenius 差|6.27084212603111e−13|<1e−9|
|正规方程残差范数|2.5279783193115193e−14|<1e−9|
|41 点广义路径与直接 solve 最大差|2.9393744364469544e−10|<1e−8|
|广义路径 Tn/Tg 最大相对差|1.1199401246067319e−10|<1e−8|
|O4 保护基响应残差|5.958605841498605e−15|<1e−10|
|RegMean 与 ridge 差|2.2453004748219393e−12|<1e−9|

该实例 numerical rank=4、因子宽度 r=4，B 不变由原作者 edit_A 内的 array_equal 检查。它不是一般保持数学秩的证明。

重新读取 41 点的 Tg、Tn、N、F 和 strength，全部有限且长度为 41；Tg 相邻最大差为 −0.0019731856965158334，F=Tn+μN 相邻最小差为 0.002241987024567127，满足原作者 1e−12 容差。按已记录 μ=0.0031271383062036703 和公开 Tn/N 数组复算 F，最大绝对差为 0。这里仅是已有数组的汇总核查，没有再算协方差、LoRA 或闭式解。

原 stdout 与 RESULT 保存的三条有限差分行逐字一致，包含 s=0.3、1、3；数值斜率以四位小数字符串保存。此次没有端点矩阵或未舍入斜率来独立重算全精度有限差分，因而仍以原固定源中执行的 slopes_ok 和 p2 为该项实际检查回执，不能把显示小数当作精确解析恒等式。P1 的 20 个随机局部扰动也属于原 example 的一次有限检查，不构成训练基线或全局最优的独立证明；全局性质依据数学稿的严格凸二次目标推导。

AlphaEdit 的数据只在 stdout 中作为该例子的附带度量出现；fam 真正通过门是 O4 与 RegMean 两项，没有独立 AlphaEdit 等价性通过门。原正文把四组数值门与附带比较明确分开是正确的。

## 加载、身份与资源

原记录确认在作者 example 前已加载规定 NumPy/SciPy 和同源 ModulePath，因此没有 NumPy fallback。stdout 的路径明确为 wsp_cl.ridge_path；实际模块集合恰为 wsp_cl、guard_mix、lora、moments、operators、ridge_path 六个，均来自 replay/wsp_cl，路径、长度和 SHA 与协议一致。22 项执行前后身份全相同，当前公开字节也重新 hash 匹配；输出 manifest 的 3 个成员都匹配，stderr 为 0 B。

实际 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0 与协议相符。wall 0.9833308330016735 秒、CPU 0.9548447360000001 秒、最大 RSS 52,520 KiB；RLIMIT_AS 512 MiB、CPU 20/25 秒、单 CPU affinity、nice 10。没有观测 cgroup OOM 计数，不能补写“已验证 cgroup 无 OOM”。禁止操作尝试为空，记录没有 checkpoint、模型前向、梯度训练、外部模型、HIA 或机器人调用。

## 可引用的研究结论

这闭合的是固定公开作者矩阵算子的实际复演：给定已学得的 LoRA 响应及指定二阶矩时，直接线性求解与广义路径在该实例内数值一致，并表现出已声明的响应/保护权衡。它没有重新让 GPT 规划或生成权重程序，没有复制 ALTER 的 VLA 训练与机器人 rollout，没有编辑本任务的 Laya checkpoint，也没有证明 Hepta 端到端质量或 NDU 收益提高。

PORTABILITY_THEOREMS_ZH.md 的原 SHA `7d4f2212f273c15a101f7f818b1ee0810752f16931920824bf978742252ed1a5` 在本轮保持不变。其固定因子宽度与数学秩区别、加权度量收缩和普通范数/未覆盖探针可放大的解析例子仍是单独数学论证；不能与本例的有限数值门合并成真实模型泛化保证。
