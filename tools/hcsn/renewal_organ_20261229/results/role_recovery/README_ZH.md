# 角色工作台的 CPU 恢复与舍入差异

**交付的是可复算的重建版。** 两个独立输出目录生成同一份 466,867 字节的 `role_time_exact.zip`。包名中的 exact 仅指分拆前后的两个时间矩阵摘要与原回执相符。整体时钟补丁和工作台归档的字节身份仍有差异。保留独立标识，不改原构建器的校验值。

| 对象 | 已发表 SHA-256 | 本次 SHA-256 |
|---|---|---|
| 0.1B 父代 | `cbca057ef08bd326d774ffb4ae4f2eacf3de41f416507c5367076024e0323776` | 一致 |
| 初始词表 | `c8ce92e19a1186bd120e3df18256ae0e74756f88899f1c1a16d49ae443ca311b` | 一致 |
| 词表增量后的权重数组 | `29d0d494994527b3e4bdcc7c5da615d73f7a43c79f2ccbc93f3313e567924e82` | 一致 |
| 原始时间矩阵 | `d8f68a60cdc7fdaab1d9c90ab322fae10614eb1ab102ae5c38196b70fa1d6e5d` | 一致 |
| 分拆时间矩阵 | `66050d0bc42bd019cb1f23266daa206cce4e6750feee5b3f98044f727c57d8bc` | 一致 |
| 分拆前补丁 | `4081e73787919ed12111f4765924e8f1206fc118016c7517d2e384439eb6ccca` | `71a3d89353e38955654d26c3085cc3714a2e538cabb62e8f2f76a5e239b5a55b` |
| 稳定时钟补丁 | `8045ff4bc3b46cddff1df124a876bc9efd8117d3e5b8e493d9d3363196caa4cc` | `8933214dc831affa3e4f238b86d0a925c2b1308ca0fd7df0c4f1680c2cbc8cad` |
| 角色工作台 | `78665453829defb9a959235524dd8cccd77cbfe1d54ab11475225af31833af72` | `8e407eb2259710a3c5ce102b1e8af8a17a70ed15f299a29052e8a6d788c83dde` |

## 重建路径和改动

- 根据[固定研究源码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f6b3ec880ee28d03f1cff548384720665043e366/tools/hcsn/renewal_organ_20261229)中 role_build、card_build 和 edge_build 的依赖，从 Git blob 清单取 44 个对象。仅按公式写权重、生成源码和解释已核验 HIA 程序，未运行历史归档、使用评测语料、拟合标签、访问外部服务或调用 GPU。
- 依据 DirectProgram.fill 和 ink.bank 重建输入、基函数、偏置和感知头。利用矩阵排列避免同时落盘数百 MB。由原 pack.restore 逐一核对 195 个 NPY 摘要，共 101,311,488 个 FP32 标量。角色路径去掉视觉头后再次核对 194 个张量、100,795,392 个标量。词表由 257 条增至 363 条，改动 115 个位置。
- 原环境使用 NumPy 2.3.5 和 SciPy 1.17.0。本次重建基于 NumPy 1.26.4，另在 NumPy 2.3.5 对照。两种环境均未安装 SciPy。以 NumPy 的 exp 与 expm1 实现 expit、exprel，Sylvester 递推生成 Hadamard 矩阵。仅计算原补丁实际读取的四个零符号相位锚点，前 23 层按事件独立复位。矩阵乘法内维每 384 项分组，先在双精度求单次乘加再回写 FP32，组间亦以 FP32 相加。该次序按公开时间矩阵摘要选定，不保证模拟任意硬件 FMA。最终补丁的 source 字段记录实际重建的分拆前补丁摘要。
- 直接将原模板应用到新生成的三组权重和源码，不填入其他版本的包摘要。分拆对自身未分拆版本的 21,504 项整数提升验证全部相等，公共列保留 2,922 项，150 项退回原值。缺少原版全数组副本，不能把余下的原件差异唯一归因于某个算子、偏置或归档实现。

## 能证明的范围

A、B 表示两种 NumPy 环境。13 个候选改变浮点点积的分块以及 expit 的实现。偏置由 64 个 FP32 字重放 16 次，时间矩阵按相对重建版的少数位置差异保存。每个候选均用数组摘要和归档摘要反查，13/13 个稳定时钟 NPZ 复原。候选不包含原版未知的完整补丁。

在同一硬件、代码和输入下，13 个候选的 24×1,024 个时间权重经 edge_precision.project 的右侧 Q24 量化后逐个相等。输入父代、add_row 及进入递推的其他控制量相同，故通过数值范围检查的路径产生相同的 Q38 系数、整数状态与余数。source 只作来源标识。偏置在末态恢复时才参与计算。

相对 A_fma384 的最大偏置差为 1.513400×10⁻⁹ 以下。按 contract 的整数上限 2⁶²，输入投影按 48 位缩放后幅度不超过 2¹⁴，此后 23 次残差投影按 53 位缩放后均不超过 512。已核验输入和每层残差输出的 24 个偏置数组全为零。残差比例 24⁻¹ᐟ² 小于 0.21，单步增量连同舍入小于 106，末层输入幅度小于 2¹⁵。终端投影同样不超过 512，各候选终端偏置绝对值小于 0.001。按逐操作 binary64 就近舍入，末层加偏置、乘残差比例、加回输入的单路径绝对舍入误差之和小于 2⁻³⁶。因此写入 Q28 之前两版本的差小于 0.21×1.514×10⁻⁹ + 2×2⁻³⁶ < 2⁻²⁸，量化后至多差一格。该界只比较各候选与 A_fma384，不能推出随后逆变换的判决对每个输入都相同。

## 检验和剩余缺口

[原工作台的三轮合成示例](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6b3ec880ee28d03f1cff548384720665043e366/tools/hcsn/renewal_organ_20261229/ROLE_STREAM_ZH.md)逐字段重放，与 results/role_hosts.json 的参考结果一致，含语义提案、1,008 项整数比较、168 个符号和两项数值摘要。普通乘法首版同样通过了该例。三轮样本不足以证明整体等价。

额外构造 32 帧，使各位置分别覆盖 0 至 31，再加入 8 帧独立固定种子输入。纯数值探针对 56 个位置都允许任意五位值，包含未必可由词表或校验帧产生的输入。首版与推荐版各完成 13,440 项状态比较和 40 次断点恢复。13 个候选复用经证明相同的前缀与状态，独立应用各自的偏置并解码。相对推荐版，最多有 608/40,960 个末态坐标改变，最大差一格 Q28，解码前重新量化时最多 54 项改变。所有候选各自都恢复了 2,240/2,240 个符号。这是一组共享输入的敏感性检验，不能当作 13 次独立评测。未穷举 280 位输入空间，未评估新增语义能力或任务完成。

## 复算

从上述固定提交提供原源码目录及其同级 direct_stem_20261227。需要 Python 3.12 与 NumPy，CPU 单线程。输出目录必须尚未存在。常规重建只运行 recover.py。profiles.py 与 roundoff.py 分别复算 13 个候选和末态界。脚本不需要联网。

```sh
python -I -B recover.py "$SOURCE/tools/hcsn/renewal_organ_20261229" "$OUTPUT"
python -I -B profiles.py "$OUTPUT/role_time_exact" receipts/profiles.json
python -I -B roundoff.py "$OUTPUT/role_time_exact" receipts/profiles.json
```

git_blobs.json 记录源码标识。receipts 下的 role_time_exact.json 记录归档成员和时钟数组摘要，role_time_exact_compare.json 保存与合成参考的逐项比较，parent_tensors.json 记录进入工作台的张量摘要。profiles.json 只含数值恢复材料。balance.py 和 arithmetic.py 保留分块及系统数学函数对照实验，常规重建不需要它们。由于机器和数学库可能不同，须同时查看 matches_original、matches_candidate 和 example_equal，三种判定不可互换。
