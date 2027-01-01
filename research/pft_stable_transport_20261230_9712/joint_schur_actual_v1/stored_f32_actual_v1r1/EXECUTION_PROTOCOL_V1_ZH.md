# Joint76 stored-F32：一次实际后处理协议 V1R1（源码准备，未执行）

## 准入对象

本步骤只接收 Root 已唯一运行的 Schur 结果：完整外层 wait4 exit0、accepted_scientific_terminal、completed_compatible、rank76/Schur rank32、7次 solve 与228个精确零残差。原 scientific commit 为7dd45d79122ae19cdd0793598ee369973e0c912a，source freeze4696B/017ea2d51e1833d03d798545ecbaec3f750f837a98fedad1e784ec74970bff45。Root 已报告完整外层进程退出；该事实在唯一新输入manifest中明确记录，并核其固定SHA。

本次实际输入五件：

| 角色 | bytes | SHA256 |
| --- | ---: | --- |
| 新Schur witness |2778927|7dabb75f9ca4d16675b3b6fda055dc914668eedbdc5d1797c8dcabed1d4b3031|
| 新Schur summary |8293|a1436bcc61852f468775cde188afd1c1f2a6388b8cf695fae5bbb7d3f2550c21|
| 原local outer receipt |6414|bc8f378e67c796da6ed0e6e8f3f494b57178e38fd8817d6021535c9c9f08fd0a|
| Schur source freeze |4696|017ea2d51e1833d03d798545ecbaec3f750f837a98fedad1e784ec74970bff45|
| 既有affine归档 |2765970|efad138bcaa85e86a703eaec5d858499de1b45a1a421741af83ee2e5f248f6aa|

新输入manifest为 ACTUAL_INPUTS_V1.private.json，1702B/SHA95141b1919434174648f2ca1afababcdbecc051174c3c7ca30e1e5ab658a7950。绝对路径来自Root实际本地记录；不存在就失败，不换源搜索或重新求解。

适配器核：原outer唯一child/完整exit0、源码七件前后相同、输入前后相同、固定local入口/helper来源、summary的witness完整写入和hash、witness的兼容/原132+新96通过标志、228个规范零残差记录、joint_dual_lower与minimum_half_energy字节表达一致、能量与summary一致。这里读取封存的共同dual证据，不再次算stationarity或Schur。失败/unknown/incompatible在RNE前拒绝。

## 输入和一次科学body

归档先核整体身份、17成员目录/大小/类型；仅打开 prepared/AFFINE_INPUT_V1.json 一项，86463B/SHA1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316。不打开旧witness/summary/NPZ或checkpoint。raw42008B capsule只base64解码一次，整体/六段/逐行hash与来源元数据全核。oldY段只参与原始字节身份，不解码为数值，不再重建旧problem hash。

固定特征顺序为protect32、teacher12、exposed32。适配器解码9728个F32 feature词、3个I64 row ID、36个冻结D hex；纯函数另解码父行384词，总原输入F32词10112。q为[0_32,D^T,0_32]的2^-298整数；D直接来自逐字固定affine_actual_spec.py，无log/exp/SVD/优化。原输入source/call/row/order、witness.input_lineage和parent metadata闭合。

analyze_joint_storage只调用一次；源码9599B/03d4e88fb50389d3456f2d20b55b1ca99f425ee53e4aa3e3c58ccf86cecdbd5f逐字复用。其rounder仅为原2541B/59b22bce2744b4e17376f6d386b70095cebb007fe566d32772ce858282b2c456。原22 controls不运行，纯函数不改。最多384次绝对权重RNE，384次精确error/half-ulp核验，新词384另列；58368残差/包络乘积及同数加法、228残差、192实际残差保护比较，以及192个half-ulp充分门比较；对应192条保护约束。只保留实际partial计数，失败不补齐。

输出1536B新行字节；全部228残差和228包络整数用规范signed hex，Fraction按规范hex分子/分母，原列序和父row IDs保留。结果含完整half-ulp指数、每行最大error、Q、stored/ideal半能量、带符号差；仅全部228精确等式成立才有非负optimum gap。192项保护slab为预先固定1/5000。teacher tolerance/native/argmax/EOS仍null；无新holdout/最优F32/部署声明。

## 最小本地入口及预算

同目录保留4个科学文件：joint_storage_io.py、joint_storage_step_draft.py、exact_binary32_rne.py、affine_actual_spec.py。再放 local_storage_once.py 和逐字原 wire_process_cleanup_v2.py（5292B/68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2）。

Root审阅后仅一次：

/usr/bin/python3 -I -B -S local_storage_once.py ACTUAL_INPUTS_V1.private.json NEW_ABSOLUTE_OUTPUT_DIR 6d2da4bbad3c43a077a0847ac9c01e078003e604c922bce597a8c4a6eb789c15 95141b1919434174648f2ca1afababcdbecc051174c3c7ca30e1e5ab658a7950

所有路径使用实际冻结绝对路径；输出目录create-only。子进程1个Popen，child为sys.executable -I -B -S joint_storage_io.py manifest out/child IO_SHA MANIFEST_SHA。纯stdlib，不安装，不触发H/云/CI/Git。CPU29/30秒、AS512MiB、FSIZE1MiB、NOFILE32、CORE0、1CPU/nice≥15；child alarm35秒，outer观察40秒/原helper最多5秒cleanup，parent alarm55秒。实际新witness2.78MiB，未以预估替代预算内成功证据。超时/资源不足保留为该唯一尝试失败，不自动扩限或重跑。

原cleanup源不改，外层显式修正no-handle launch_unknown：Popen尝试后无handle时terminal_unknown=true、whole_child=null，不采用helper的无process即零费用推论。有handle时只观察/清理自有进程组，wait4的直接child CPU/RSS/终态保存；该child不创建其它进程。parent成本截止final receipt前，非完整端到端费用；外部Root还需观察outer真实退出。没有声称Python服务费用已测。

## 留存

子目录最多INTENT、1536B行、≤1MiB完整diagnostics、≤128KiB receipt，日志各≤64KiB；完整原件由Root保全。child读操作/核心调用partial计数、来源/五输入/manifest前后身份与输出写入状态保存。入口下的原始文件不覆盖；文件写失败不可把已写候选当成功。被不可捕获杀死或介质失效时，receipt可能不完整，outer保留已观察wait4和文件状态，不凭空补造。

此包准备期间只做文本/哈希/Git不可变对象操作，以及一次Root允许的现有JSON键/形状/身份读取；没有导入新模块、执行RNE/solver/旧资格或模型。待Root完整审阅及实际准入，当前stored候选尚未生成。

## V1准备期审阅修正

V1 tree51a3a47bd19e655ab571e4b11c23ff06e2f79a88未执行且保留。R1仅修正：ready显式允许有限metadata float并拒绝NaN/Inf（科学Fraction和整数路径不变）；wait4返回成功后再核40秒观察截止；最终stdout在receipt写失败重编码后仍核65536B上限；明确192条保护约束对应两套各192比较。外层嵌入driver pin随之更新。原输入manifest、三个数值/spec源和cleanup、阈值与预算逐字不改，0旧资格或科学重放。晚终态只能记录失败和已观察成本，不能以cleanup终态覆盖预算失败。
