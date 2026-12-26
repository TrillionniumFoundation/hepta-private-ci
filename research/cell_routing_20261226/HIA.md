# 在新面板上重建 HIA 编译器并执行 Chain 全头残差核

**原生执行通过。** [编译摘要](hia_bootstrap.json)和[运行记录](native_result.json)分别绑定程序和算术。初次稀疏材料缺 HIA_CORE_LOWERING_ABI.json，保留此失败。补齐同一 Git 树的六个 ABI 定义后，在新目录执行原引导器。编译器稀疏检出含 392 个实际文件，核对 Git blob、提交和原始树。B1–B3 相同，修改传播的 M1 不同于 M2，M2 等于 M3，独立编译器能复现自身。Python 提供初始种子，后续编译由 HIA 生成的机器码完成。未执行完整上游冷构建验收。

## 从训练到独立算术复核

[执行器](native_residual.py)重新提取已绑定的公共行动前缀，读出[第三轮](ROUND3.md)评分前固定的模型。使用二值特征和独热目标独立计算 Gram 和动作优先的右端。输入带末列偏置。将计数左移 48 位生成 signed i128，读出系数按 Q24 取最近偶数，四倍单位正则仅加一次。原 HRV1 编译成 29,544 字节共享库，GNU ld 2.44。独立进程只载入封存产物，不载入 hepta Python 包。

- 两域分别测试原头、直接解、逐试次递推、校准选择的头部 Adam。八个输入共 8,060 个 Q72 残差坐标与 Python 任意精度整数逐项相同。直接与递推的输入数值相同，不能计成独立模型。
- 每种输入各测末坐标申报错误、跨块 Gram 改动和工作区短一字节，共 24 次拒绝，均未改变输出。核验输入、保护区和工作区尾部，工作区内部可以改变。两次从不同训练输出重建，公开记录逐字相同。
- 原生程序验证的是所给残差，较差的权重也可以提交正确残差。当前不包含 Rust 运行、发行者认证、授权证明、执行器切换或模型效用验收。

令 A=XᵀX+4I，B=XᵀY，R=AW−B。对目标 ‖XW−Y‖²+4‖W‖²，代入最优解 W* 并展开，交叉项为零，差值为 tr(RᵀA⁻¹R) ≤ ‖R‖²/4。这里 A 确由本地行算出，最小特征值至少 4。记录中 gap_numerator 是 ‖2²⁴R‖²，gap_denominator 为 4×2⁴⁸。直接法和递推法的目标差上界，航空 1.817×10⁻⁷，零售 2.400×10⁻⁶。Adam 的上界很宽，不能解释为实际损失。只有当前固定平方目标适用此界。

## 重建入口

使用 Linux x86-64、Python 3.12、NumPy、threadpoolctl 与 GNU ld。先执行[第三轮复算](ROUND3.md)，保留工作目录。变量分别指向以下固定源码的检出路径。

| 变量 | 版本 |
|---|---|
| HEPTA | [HIA 编译器](https://github.com/TrillionniumFoundation/Hepta/tree/f33d8da316de8fdf27b504371f1a5310997ff548) |
| BOOT | [Chain 引导脚本](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/8089632b9307882fdade69e20d951bcdcf6d3d15/hia/tools) 所在仓库根 |
| ORIGIN | [原编译器绑定](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/f11f84e83efb62e46dd8e1b23fc58fb041af00ec) 所在仓库根 |
| PROBE | [HRV1 目录](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/f1c354e86cd016b27ef607189ad21142ce8a0ef1/qualification/trajectory-useful-learning) |

~~~sh
set -eu
HIA_TOOLCHAIN_ROOT="$HEPTA" python3 -B "$BOOT/hia/tools/bootstrap.py" --output "$work/hia"
python3 -B native_residual.py "$TAU" "$work/models" "$ORIGIN" "$HEPTA" "$work/hia" "$PROBE" > "$work/check.json"
cmp "$work/check.json" native_result.json
~~~

Python 和 ld 参与构建，宿主仍负责会话、加载和证据。输入、输出和工作区必须互不重叠。数值通过不证明 HIA 比其他实现更快。
