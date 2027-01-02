# 已保存视频张量独立接合：实际结果

## 结论

唯一新核验任务 rog / 1a2d4859528-5600-3efc 已 exit 0，完整、持久化、确认双 EOF（stdout 323 B，stderr 0 B）。源码中只有一次核验入口，实际进入 1、返回 1。153 项实际检查全部通过；随后对保存件和调用回执执行的独立回收接合为 85/85。原视频五批前向、优化器、NDU 求解器、MM 算术均未重放。

独立读取结果支持以下有限结论：本次保存的 12 个 PT 容器、15 个张量能够在不导入 Torch 的读取路径中完整解码；五批 FINAL100 与完整端点、COPY 与最后 context 帧、三步 FP64 混合与最终 FP32 交付均逐字一致；从 COPY、DELIVERED 和 target 的原 binary32 位独立累加得到的 34 条精确 MSE 与生产者记录相同。

该接合仍是这份固定保存输入上的字节与数值事实，不是总体泛化、任意 Torch pickle 安全、全部机器浮点实现、原模型因果效果或实际收费完整性证明。

## 固定身份

| 项目 | 字节数 | SHA256 |
|---|---:|---|
| 原完整视频 archive | 13,596,842 | 11fa4d0c31179df0ae41c4b602ba2d4be8d716fcfc7e37698e1b0d7eb9e64450 |
| 新 RESULT.json | 281,665 | 17b6de7bde1c2a46c2f553156771539a451a42d3da4420d31d639420efa0c2cd |
| BEFORE.json | 28,623 | ac78e7b3049b372dae0e5d9a0a3c2f1b2bf4ddec4399bf3cdd4f2e8d8eee32ca |
| PROGRESS.jsonl | 58,676 | fb0e02b4dbb99fe9de031f873df28bf8596b388a803a2154dbacad89438a6999 |
| START.json | 431 | b5dd10a207b190602ebc0681cb7ac83009fa79e0112d67a0b6afde7604cf0a8a |
| FREEZE.json | 2,258 | 12ee83a294de5efc8a07f6b2235de0788a9c3c2c8ab049c6c2cc966563caf418 |
| COLLECTION_JOIN.json | 10,042 | 42e332f68e2f2c8763b0b3074bd548841ee404644a043c7076cd8703866721a5 |

- 原 archive 的不可变 Git blob：91b5416ae284a1780367b13af9be5fb1243f5475。
- 执行前完整 SOURCE_ONLY 包：2494b243864a99cc81085c6f8fb1378c2705875d，268068 B / fc673af2e5bb85be453abc5dc7fba55eebb53bdf165957ba86e2fa2803fcf68e，已整件回读。
- 全部已取得 H 调用应答及请求：9b163e4b7fbcee3c68c1377e003ba3bae9251c15，575615 B，已整件回读。原始应答保存为 opaque text，未用 JavaScript 数值重写原整数。
- 较早已完成的部分回收 checkpoint：1fcd6a491ad811d871f0c61b6895ace4f99ac72f。
- 唯一 operation key：ndu-r399-video-saved-tensor-join-282018-v1。
- 远端新根：/home/qian-qi/ndu-r399-video-saved-tensor-join-282018-v1。
- 原 H request digest：60b51e22d6531d4886d7ee9dde2dd7ba69c44f18752eaaf1c9c03ae07941e347。

源码、CAPSULE、FREEZE 为执行前原件；实际 before/after 记录核对其应用身份。五份远端结果/进度原件已完整重新取回。原 13.6 MB 输入 archive 不在此包中重复复制，保留其完整不可变对象与实际前后字节身份。

## 原始像素运算与负结果

原冻结权重始终是 263664964253/2199023255552，binary64 字为 0x1.eb1d4094e8000p-4，转换误差为零。五批大小为 8、8、8、8、2，先 camel 的 0..16 窗，再 goat 的 0..16 窗。每窗有 4×3×32×32 = 12288 个标量。

读取器处理 87 个 ZIP entry、647 个允许的 pickle opcode、37 次允许的 GLOBAL 查找。GLOBAL 只映射至本地存储标记、空 OrderedDict 及本地 ndarray 重建器；没有调用原 Torch 重建函数或加载模型。每个完整存储的 dtype、shape、stride、offset、CPU 位置和字节长度均验证。原 archive 的 28 个普通成员全部读取；所有原生产 evidence 的完整 pin 均接通。

六项完整数组比较各覆盖 417792 个标量，共 2506752 个 word 比较：
1. 五批 FINAL100 拼接；
2. COPY 等于最后 context 帧重复；
3. FP64 separate subtract；
4. FP64 separate multiply；
5. FP64 separate add；
6. FP32 final rounding。

原 FP32 舍入改变 417109 个标量，最大绝对差的精确 binary64 hex 为 0x1.ffff9d6000000p-26。这里只报告实际值，不把它解释成未证的统一硬件舍入定理。

独立 MSE 算法直接解 binary32 符号、指数和尾数，得到整数乘 2^-149；执行 1253376 次 word 解码、835584 次整数平方。每条平均的共同分母为 12288×2^298，生产者的 float.as_integer_ratio 路径未被调用。

| 经验量 | 近似显示 |
|---|---:|
| COPY pooled MSE | 0.0031474688191347367 |
| DELIVERED pooled MSE | 0.0029857660973125737 |
| COPY − DELIVERED pooled MSE | 0.000161702721822163 |

上述小数仅用于显示；完整有理数在 RESULT 与 COLLECTION_JOIN 中。

34 条窗口里 32 条改善，2 条变差，零条相等。负结果均来自 camel：
- start 5：COPY − DELIVERED ≈ -4.803340550292959e-7；
- start 6：COPY − DELIVERED ≈ -3.6163454437196796e-6。

没有按这些 test 结果重新选择权重、删除窗口或改变验收菜单。此处没有重新计算 NDU；它为根端已完成的 test NDU/MM 接合补上原始张量到精确 MSE 的独立链路。

## 资源、身份与留证

- Python 3.12.3 的完整解释器字节固定；NumPy 2.3.5 的 origin 先验固定，实际加载的 86 个 NumPy 源/二进制/cache 文件在前后完整读取并比对。
- 四源码、FREEZE、解释器、原 archive、86 个 NumPy 文件的前后内容与稳定 stat 相同。stat 排除 atime；包含 device、inode、mode、uid、gid、nlink、size、mtime、ctime。
- 实际 188 次受限文件读取，共 82965833 字节；无首错、次错或 stop signal。
- 单 CPU affinity [0]、nice 15、CPU 60/90 秒、AS 1 GiB、FD64、CORE0、FSIZE4 MiB；外部 H timeout120 秒。均为上限，不代表消耗量。
- owner 的 elapsed_ns 为 2033138426；终点在 RESULT 持久化前，不能直接视为端到端 H 计时或账本费用。
- 模型、Torch import、优化器、选重、sqrt/isqrt 均为零。额外读取和保存确有工作量，不把它当免费科学。

完整进度流逐条保存已返回张量与已完成 MSE 行，随后 RESULT 单独保存全量 journal；未按实际正负结果改变路径。

## 保留的两项辅助失败

1. PROGRESS 的第一次只读 binary_read Promise rejected，原外层输出中的 reason 为 {}，没有取得应答正文或错误细节。该失败的确切原因未知；早先简述“连接失败”不作为已证事实。原请求身份和这项缺口单独保留。随后对同一 immutable version 的新只读请求完整成功；没有重启核验任务。
2. 本地 COLLECT_SAVED 首次仅发生 SyntaxError（缺一个右括号），脚本未进入执行、未读取或生成回收原件。保留旧源及原 exit1，新增一字符修正并 AST-only 解析后，执行保存数据接合得到 85/85。未改远端源码、任何数值结果或有效断言。

这些辅助失败均不伪称没有发生，也不替代唯一远端实际的 exit0 和全部原件。
