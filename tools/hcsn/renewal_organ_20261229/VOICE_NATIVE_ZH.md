# 把五代语音关系权重接进真实 Hepta Neuron

[第六组独立评分](results/filmsixth/SIXTH_GATES_ZH.md)之后做的接口复核。重放 44 份冻结预测，额外记录每题实际选中的列，继续隔离第五组未标样本。没有重新选版本。解码出的每个关系文件都与封存时一致。主体定位和图仍用原路径。

## 可直接加载的参数

[49×375 的 F32 读出](weights/role_linear.safetensors.b64)用 Base64 存放，解码后为 73,764 字节。第 j 列在其关系程序对应的行上填 1，其余填 0。有效程序共 47 个，49 行索引依照 598 个原关系码的不同取值排序。另有[每一处的期望旧值与新值](weights/role_linear.json)。[直接生成](linear9.py)只读已接受的关系位，不读取题目或答案。承载声学上下文的 1,175,460 个 Q15 数值仍是[前一步](FILM_FIFTH_WRITE_ZH.md)的产物，不能用这份小矩阵替代。

[逐代回读](roleprobe9.py)在本地、Mac 控制机及 Linux 桌机 CPU 上使用同一套已知布局的自建字节。起点是新建全零矩阵，按 75 列写入五次。每代连同起点都覆盖 375 个单位输入、17 个混合输入，全部 2,250 个单位响应和 102 个混合响应均正确。最后依次撤销，五个前驱文件均按完整字节相符。重复元素、旧值不符和超范围三例都被拒绝。原生控制器发布接口仅支持 Linux，Mac 上另一次读取模型时资源限制未能初始化。这里的文件校验仅适用本项目自建布局，没有把上述两个失败计为成功。

## 原生编辑与零漂移条件

直接把 375 维和 49 个输出送到 [Hepta 编辑器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4c8fa723be90f21e03e30f4b4538df6048e3f9b4/codex-rs/hepta-neuron/src/weight_edit.rs) 超过单次 256 维与 16 个输出的限制。[实际 Rust 程序](voice_stem.rs)按五段输入与四段输出求解。目标是选择绑定程序得到单位奖励的一步动作价值。它衡量是否读出指定程序，不能指示程序对新题是否正确。

对每段先给零输入保持约束，再给 75 个单位输入的目标。增广行首个方向是偏置基，后续行去掉偏置分量后逐一成为标准基。故秩为 76，解唯一，偏置为零，单个目标只有 0 或 1。乘加正交化在此顺序仅出现可精确表示的内积与单位范数。按段少掉零输入约束时则有共同平移自由度。若某一行有 m 个正例，最小范数会令偏置取 m/76，其余 75 个系数各减去同样的量，空输入也会误触发。此处明确禁止了这种漂移。

20 个子问题的实际残差均为零。每代不同输出块的平方范数加和为 75，写入的所有参数逐个比对。全部权重展平后与原来 598 个有监督列拼接，真实 MultimodalStemProjectionV1 接受 49×973 的 Q24 矩阵。输入为选中地址的单位向量。单位值 2²⁴ 自乘再整除 2²⁴ 精确，所有输出落在 0 和 2²⁴。对非单位输入不承诺不会超过宿主八倍幅度上限。

## 回执

- [地址记录](results/voice_trace.json)保留本机重放收据与私有地址文件摘要。该文件包含原始费用与地址，不发布逐题内容。
- [原生回执](results/voice_native.json)包含起点与五代共 5,838 个基向量和 4,608 个实际读出。新增列使用数依次为 0、58、91、135、202、234。逐条独立复算来源、清单与输出摘要，六份程序序列与[封存值](results/sixth_seal.json)完全一致。另有 20 例互斥编辑、30 例不合法投影拒绝。
- 这项测试只覆盖单一输入槽的关系投影、代次和参数恢复，未向生产 Cell 提交更新，也不能取消已经执行的设备动作。

## 复验

先按[原生三库](AV_NATIVE_ZH.md)准备固定的三库离线构建目录 BUILD。用 Rust 1.95.0 编译，链接已有 debug 库，[程序](voice_stem_build.py)另核对 202 份输入。已构建依赖需要出自相同源码。二进制摘要可能随路径变化。下列 DATA 变量沿用[原始推理](FILM_SIXTH_PLAN_ZH.md)，WORK 是新建空目录。为不更改跟踪器的输入位置，运行时把封存记录放在同级文件夹中。
~~~sh
base64 -d weights/role_linear.safetensors.b64 > "$WORK/direct.safetensors"
python3 -I -B linear9.py weights/film_fifth_guard.json "$WORK/check" | cmp - weights/role_linear.json
cmp "$WORK/direct.safetensors" "$WORK/check/role.safetensors"
python3 -I -B roleprobe9.py "$WORK/check/parent.safetensors" weights/role_linear.json
python3 -I -B voice_stem_build.py "$BUILD" "$WORK/project"
cp -n results/sixth_seal.json sixth_seal.json
python3 -I -B sixth_trace.py "$NEW" "$PROJ" "$DICT" "$GALLERY" "$THETA" "$CTX" "$COST" "$KEYS" "$TEST" "$WORK/predictions"
python3 -I -B voicecheck9.py "$WORK/address.npz" "$WORK/project" "$WORK/check2" results/sixth_seal.json
~~~
