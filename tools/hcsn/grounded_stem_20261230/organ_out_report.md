# 同一 HCSN 状态能否交付三语回执并撤销

**24 条离线核对链全部完成初次交付和撤销，48 份回执的四路内容一致。** 接收端对 36 个不同状态分别从正文、可见画面、每一帧和实际语音波形恢复了语言、任务、编号、版本和结论。793 个预期拒绝案例全部拒绝。任务限于数值求和核对与文本行数核对，结果限一致、不符和撤销。

这是[代码与协议冻结](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c31fab34e3b7d74d5a93435b0649c398145b422b)后可重建的有限协议验证。场景在开发时已知，不能视作未见用户任务。没有调用设备控制接口、播放语音、发送消息或发布测试媒体。

## 从任务到四种文件

原仓共享基座方案要求先形成语义计划，再分开处理各种输出，检查资源、内容和产物身份。已有 Rust 多模态输入投射、数字听写和动作选择分别解决其他环节。这里按 [organ_out_protocol.md](organ_out_protocol.md) 的分工补上从状态到交付的路径。

1. 宿主对固定小整数序列求和或数行，与声明值比较。在 0.1B 母体的七槽模板上写入四条首层驱动及对应 ACT 行，相对模板改动 7,140 个 F32 元素，相对母体共改变 230,421 个。子代总计 100,824,092 个参数，有序 F32 摘要为 `31e325f2332679fc57b1675d8ae7973bf2b464cddbeefe9840bae906a30d833e`。CPU 实跑 24 层，前三行的命中、不符、撤销分数进入 HIA v9 选择器，最后一行给出语言、任务和编号。版本由结论决定。
2. 只把这一个状态交给四种渲染函数。以 12 个地址和六个证据位的所有 64 种取值独立检查，768 个输入中 36 个合规状态被接受，732 个拒绝。再用 48 个实际任务事件前向，合计 816 个物理事件、3,264 项译码及 816 次 HIA 选择。逐项与手填整数分数相符，最大数值误差低于 1.96×10⁻⁷，拒码界限约 3.27×10⁻⁶。
3. 初次回执须在四路独立解码相符且匹配本地操作预期时才被接收。接收端确认的键与版本返回到下一次物理推断。第二次输出把同一编号的状态改为已撤销。24 次撤销复用 12 个不同的撤销语义状态，但各自的前驱摘要不同，48 个回执摘要全部不同。内存账本只保存当前状态，不能从已交付文件中抹去信息。
4. 在固定 Hepta VM 中直接汇编原仓 v8 的 [budget_guard.hia](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/experiments/multimodal_output_portfolio/hia_budget_guard_20261229/budget_guard.hia)。每条链初始 1,048,576 字节，首份回执的实际 HIA 返回余额用于第二份。最终余量介于 441,754 与 548,610 字节。共调用 121 次，48 次正常交付和 36 次刚好够用均返回，36 次少一字节和 1 次 u32 溢出触发 trap。程序核验交付字节总数，未复跑原生 ELF 或限制渲染前计算成本。

| 通道 | 不同内容数 | 每份字节范围 | 接收端核验 |
|---|---:|---:|---|
| UTF-8 文本 | 36 | 173–193 | 解析标题、段落、语言、status 与朗读更新属性 |
| WAV 语音 | 36 | 210,982–269,074 | 直接从 PCM 计算短时频谱，匹配有限短语 |
| PNG 图卡 | 36 | 17,289–21,837 | 从像素读显示字形、颜色与图标特征 |
| APNG 三帧 | 36 | 17,639–22,188 | 逐帧读取正文，验证 3×500 毫秒和进度顺序 |

## 故障、扰动与未闭合边界

| 条件 | 拒绝 / 预期拒绝 |
|---|---:|
| 逐一缺少一条路线 | 144/144 |
| 单路换为另一结论 | 144/144 |
| 单路换为不同语言、任务或编号 | 144/144 |
| 四路一起替换，仍绑定原本地任务 | 36/36 |
| 错误无障碍属性、静音、擦除画面结论 | 108/108 |
| 动图少帧、逆序、帧间结论不同 | 108/108 |
| 预算少一字节或整数溢出 | 37/37 |
| 旧回执复活、重复撤销、无前驱撤销 | 72/72 |

当四条路线同时替换成另一组自洽回执时，仅检查通道一致性会接受全部 36 组。外部可信状态绑定才能辨别这类错配。同理，若原始判断本身错误，四路一致也不会把它纠正。此处使用同进程受信预期与内存账本，没有生产签发、持久撤销或身份认证。

语音是 eSpeak NG 生成的普通话、美国英语和西班牙语。收端独立构建对照语法和模板，每个短语在另一个进程调用同一语音引擎。36 个模板中最大非自身频谱余弦为 0.94675。对同一合成音频施加 0.8 倍增益和固定弱噪声后，36 个状态仍全部恢复。没有真人可懂度、开放听写或跨引擎证据。图像读回依赖同字体和排版，动图仅有三帧进度变化。文本检查无障碍标记和内容，没有真人读屏验证。

HCSN 在本次决定有限状态，手写代码负责比较输入、渲染、权限与协议检查，外部合成器负责发音。没有测得大容量对质量的贡献，没有开放式文本、图像、语音或视频生成，主干无新训练。每个核对任务的结果与撤销都在独立试验账本中处理。

## 复验

在包含完整结果的仓库根目录运行。按 [desktop_expand.md](desktop_expand.md) 准备只读 .scaled/weights/0.1B。按 [hia_v11_full166.md](hia_v11_full166.md) 取 Hepta 提交 da1756d9ee9a7b60e6418c8b63ab43edc07a093d 到 .hia_v11，需 hia_v11_sources.sha256 内的 hepta/ 子集。使用 Python 3.12.16、NumPy 2.3.5、Pillow 13.0.0，在 Linux x86_64 运行。需要系统字体 NotoSansCJK-Regular.ttc、NotoSansCJK-Bold.ttc，具体目录和文件摘要见 organ_out_trial.py。TTS 库和 364 个数据文件的摘要也由该脚本校验。

```bash
set -eu
base="$PWD/tools/hcsn/grounded_stem_20261230"
(cd "$base" && sha256sum -c organ_out_frozen.sha256)
python -B "$base/organ_out_verify.py"
work="$(mktemp -d)"
python -m pip download --only-binary=:all: --no-deps -d "$work" espeakng-loader==0.2.4
wheel="$(find "$work" -name '*.whl' -print -quit)"
printf '%s  %s\n' 08721baf27d13d461f6be6eed9a65277e70d68234ff484fd8b9897b222cdcb6d "$wheel" | sha256sum -c -
python -m zipfile -e "$wheel" "$work/tts"
export ORGAN_OUT_TTS="$work/tts/espeakng_loader"
export HCSN_WEIGHTS="$PWD/.scaled/weights"
export PYTHONPATH="$PWD/.hia_v11:$PWD"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$base/organ_out_test.py" -v
python -B "$base/organ_out_trial.py" --vm .hia_v11 --weights "$HCSN_WEIGHTS" > "$work/replay.json"
cmp "$work/replay.json" "$base/organ_out_results.json"
```

6 项单元测试覆盖原始预算门、状态真值表、撤销反馈、三语可见内容、真实物理前向与接收账本。另用标准库检查汇总的来源、数量和结构，六类改动均拒绝。独立重建须重算原始波形、像素与模型数值，依赖或字体渲染不同可能造成摘要差异。
