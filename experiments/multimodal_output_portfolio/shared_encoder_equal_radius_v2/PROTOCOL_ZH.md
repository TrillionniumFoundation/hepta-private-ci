# Equal-radius V2：规范化保存解并继续未完成菜单

状态：SOURCE_ONLY_UNRUN。实际启动由 `/root` 统一完成。本包不包含新 H、模型、控制求解、区间计算或训练执行。

## 1. 原始失败与唯一修复

V1 的原 H 是 `rog/1a2c346ac33-49c7-19525`，原请求 digest 为 `e81eafee40e4ffdd9cda3d0cd4d3ed0312562593239251b5a42654fb7c05f199`，fingerprint 十进制原值 `16725999503926427613`。原终态 exit 1、完整且 durable、非 timeout、无自动重试。原原件保留在 `authority/`，没有改成未执行或成功。

原 V1 已生成全部 16 个候选参数，实际完成第一个案例 `s34101-joint-r0-public_0` 的一次 B1 encoder forward 和一次 `ObservedGapAccepted` 控制求解。首次 P160 调用只记入 `saved_forward_entry=1`，随后在第一个 length 向量的 shape 检查失败，0 个区间返回、0 个 root 包围。后 63 个案例没有开始。

确定根因是表示层边界：原 `Profile` 强制四维向量为 tuple，`Profile.binding()` 通过 dataclass `asdict` 保留 tuple；`solve()` 在内存中保留这个 binding。原区间入口 `enclosure.model.vector` 明确只接受 `type(values) is list`。先前 40 端点资格的候选来自 JSON 文件，已有 list；V1 直接传了内存 solution，遗漏了这个交接步骤。没有证据表明数学公式、半径、原控制解或原区间公式需要变化。

V2 唯一数值入口修复是 `saved = parse(canonical(solution))`。新 `radius_normalize.py` 在 P160 调用前同时检查：

- dict 的全部字符串键和对应值不变；list/tuple 的顺序及长度不变，tuple 只改为 list。
- 每个 str、int、bool、None 保持精确类型与值；不把 bool 当 int，也不经浮点中转整数。
- 每个有限 float 的原始与规范化后 `struct.pack('>d', value)` 必须相等，含负零；任何非有限值拒绝。
- 规范化 JSON 再序列化必须稳定，且加一条换行后的全文 bytes/SHA 必须正好等于本案例已持久保存的完整 solve 文件。

这个 gate 使用逐值和逐 word 比较，摘要仅用于记录；没有以摘要替代相等检查。每次最多 16 MiB JSON、深度 64；访问节点数不超过 JSON 字节数加 1。所有检查使用原共同绝对 deadline。失败时已有 solve 文件、TRACE、attempt、首错和工作前缀保留。

## 2. 真实前驱读取与复用

新独占根与 key 是 `/home/qian-qi/ndu-shared-equal-radius-282018-v2` / `ndu-shared-equal-radius-282018-v2`。V1 根仅按精确定名文件读取，不覆盖旧文件、不调用旧入口。

`RECOVERY_INPUT.json` 由真实 BOOTSTRAP 和 stdout 构造，绑定原 46 个输出、37 个 source/bootstrap 输入和 BOOTSTRAP 自身，共 84 个命名文件。每件都使用原 bytes、SHA256、九字段 metadata。读取后再次收口核同。旧目录的 collector 新增目录不影响文件身份门；不得把目录未改动当作本方案检查结果。

`radius_resume.recover` 在新科学调用前核实：原 H1 的首错和菜单前缀；原 aggregate RESULT 与首个 case 正文；原 source 和 input 首末相等；原受限关键 runtime 文件和 package 身份相同；原 16 proposals 的原参数、原公共初值、原 step0 train 梯度来源与全部 80 个参数 word；原首 solve 的成功门、全 profile、公共 context、原 encoder forward content ID 和 same-forward content ID。

这不是重新认证真实生成质量；内容 ID 只连接已经观察的原合成实验、参数、输入与保存解。原 runtime 的动态 maps 不要求相等，也不声称完整 Torch 动态库字节闭包。

复制到新根的 34 个原文件只包括：16 个 `.f64le`、16 个 proposal JSON、原 `PROPOSAL_INDEX.json` 和第一个 solve。它们逐字复制，内部原路径和 metadata 不重写。`RECOVERY_BINDING.json` 同时记录原身份与新副本的实际身份。后续参数赋值仍从原 640 字节文件解码并逐 word 回读；不重新算梯度、范数、半径、scale、候选或修正参数去凑等长。

## 3. 固定执行顺序与计数

先读取所有原件并完成复用 gate，再沿原环境导入与 runtime 身份门。首先只对原第一个保存解执行规范化及 P160；这一案例没有新 forward 或 solve。该区间若失败，停止剩余科学菜单。成功后才建立原两个 seed 的 B1 只前向模型，覆盖余下 63 个固定案例。

| 项目 | 原 V1 已发生 | V2 完整成功时新增 | 两次谱系的逻辑菜单 |
|---|---:|---:|---:|
| 参数候选构造 | 16 | 0 | 原 16 个固定候选 |
| 原候选精确副本 | 0 | 16 份参数及记录 | 相同 80-word 候选 |
| Encoder forward | 1 | 63 | 64 |
| 控制 solve | 1，accepted | 63 | 64 |
| P160 入口尝试 | 1，shape 拒绝 | 64 | 旧失败另存，64 个完整新包围 |
| P160 返回 | 0 | 64 | 64 |
| 保存 root 包围 | 0 | 320 | 每案例 late0..3 再 outer |
| backward / FD / 训练更新 | 0 / 0 / 0 | 0 / 0 / 0 | 不执行 |
| 初始端点区间复用 | 8 个已存在初值 | 8 个原件重核 | 不重新包围初值 |

V2 的 63 F 包含 189 次 linear forward、4158 weight MAC、882 bias add、378 tanh 和 504 sigmoid 元素。两个 model 初始化、两个 manual seed、两个保存初值赋值和 16 个候选赋值是新进程必要的模型装配；都独立计数，不冒充旧进程原初始化。

V2 64 次规范化记录 attempt/return；64 次 P160 计入新共同 Work。原失败的 `operation_calls=1` 和原 proposal 精确算术 13118 次保留在历史记录，不从新账里抹去，也不再执行。

完整 64 端点之后，沿父 `radius_compare.py` 原字计算全部 32 个逐 context 方向比较、16 个 split 方向比较、64 个初值比较、32 个初值 split 比较和 16 条仅 train 接纳记录。所有半径、负值和未知均保留；eval 不选择，不宣称新 heldout。仍只报告同名义半径与实际 dyadic 位移范数差，不宣称两方向实际长度完全相等。

## 4. 原资源界与失败处理

H 900 秒、CPU 100%、2 GiB、nice 15；共同科学截止 780 秒，收口 840 秒，bootstrap 收口 880 秒，全部从同一起点计算。不新增 child、网络、安装、模型训练或旧 job 操作。Python、Torch、源、law w/20、fee/clock/targets、控制域和原控制求解 stopping 门全部继承原件。

原控制求解每个入口 evaluation cap 10753、outer updates 256、line steps 40、root updates 64、原 observed gap tolerance 不变。新 P160 仍为 P160、exp32、log1p64、整数 4096 bits、全菜单 2,000,000 Work 操作上限；不因旧失败增加上限。

读上限 2 GiB；单输出 16 MiB、普通输出合计 256 MiB、失败收口额外 16 MiB；trace 8 MiB；stdin 和部署源各不超过 1 MiB。新标准成功输出 300 个，原 299 路径加一件 `RECOVERY_BINDING.json`。旧 34 文件副本计入相同物理输出总帽。BOOTSTRAP、输入、源与实际输出全按 create-only/完整写入/fsync/目录 fsync/原首错保存模式继承。

任何恢复身份、规范化、模型、solver、P160、计数、收口错误都停止依赖后继。当前菜单没有重试逻辑。首个失败 case 的 `first_error` 仅在新 case 字段表示本次尝试状态；原 case 的首错全文独立记录于 `original_failure_retained` 与 `historical_v1_failure`。原结果及原字节保持不动。

## 5. 范围

这是固定合成 shared-encoder NDU 的方向比较和保存策略区间分析。P160 包围的是实际 F64 参数/输出所定义的同一实数控制目标；没有包围 Torch 神经函数本身，没有完整 80 参数真实梯度误差界，也没有真实外部生成质量或泛化结论。数学、law、费用、阈值及半径菜单均未为通过验证而修改。

根节点在完整源、输入、预算与原始输出保留接合之后统一派发唯一新请求。本文件及新 future RESULT 状态仍为 SOURCE_ONLY；不填未来 success 或 Root accepted。
