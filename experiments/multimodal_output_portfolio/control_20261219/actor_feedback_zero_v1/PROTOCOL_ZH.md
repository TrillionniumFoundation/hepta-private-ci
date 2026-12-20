# Public feedback residual：零初始化与梯度资格协议 V1

## 1. 本轮要闭合的问题

本轮只检查一个新策略接口能否以零参数保留固定 `677ddee8…` 模型的实际 F32 行为，同时保留对新参数的真实 Torch 反向路径。它不是一次训练、策略搜索或模型接纳。成功的判定名为 `ZERO_INIT_QUALIFIED`；失败保留全部已经产生的原件，后续不得将局部通过当作资格通过。

研究动机来自 `../actor_feedback_state_v1/` 的已保存输出诊断和 `../actor_law_oracle_v1/` 的固定根连续放松严格界。旧的 22 个 F32 输入把这批训练数据的 64 个公开历史合并为 40 类；添加只读 encoder 记忆 c 仍是 40 类；实际输出反馈转为 F32 后可恢复这批输入的 64 类。B 公共历史可行 CE 下界与 C 旧输入类 CE 上界之间有严格差距，但这没有证明本轮的 100 个共享参数能实现改善。已有舍入 B 方案含 STOP=12，并破坏原 video floor，不能当作本架构可拟合的合格目标。

这里的“恢复 64 类”仅指固定训练域的可判别性，不声称一般 Markov 充分性、全局神经网络可实现性或新输入泛化。

## 2. 固定来源和输入

原源码快照为 `38a12d6bd2631c18ff9316236b129301fe766b10`；此前边界扫描科学冻结为 `5e56beb48a89cdb562252139adc502dea5ba3f43`。本轮复制其 support 与 212 项资产身份合同，字节保持不变；`SOURCE_REUSE.json` 写明原函数和本轮函数的逐字差异。实际源、资产内容与源码提交必须由外层准备器在运行前逐字核同；`--frozen-commit` 只是记录声明，不自行证明 Git 身份。

固定比较模型与原质量下限为：

| 对象 | 完整身份 |
| --- | --- |
| 基线 checkpoint | `677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8` |
| 基线 functional identity | `c836a1be573d0fca8623ee02feaba025ad17cb27e0d7ecae7c19ef24e26cfca1` |
| 原 32 floor checkpoint | `95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2` |
| 原 32 floor functional identity | `6d982f3218a6da6edd5dc5d185b3fd4f2d3aa05f74a6b5d64e25d139dca6c664` |
| 16 包输入 manifest | `909d479dfe4b72615bbafa36ea5973dda1266cf816abdca74e978b0226fa644c` |

这不是声称 `677d…` 是其他研究分支的最新模型。它是本轮预先选定、可逐字比较的已接纳起点。

固定训练顺序为 P06_02、P09_01、P14_03、P08_25、P15_11、P16_02、P12_05、P22_105。固定开发顺序为 P03_26、P26_30、P28_23、P32_07、P02_13、P11_21、P04_26、P07_18。开发资料已被此前研究使用，不是独立最终测试集。本轮先完成训练域资格、写入 `TRAIN_QUALIFICATION.json`，再读开发域媒体/状态/评分进行兼容性检查；不进行参数或候选选择。

bank 是固定真实媒体派生的受损输入与重建目标，四行冻结 encoder embedding 已保存。本轮检查这些实际字节、链接与解码，不重跑基础 encoder，不把合成创新符号或小型生成头说成全尺度自然多模态训练。

## 3. 唯一新增路径

保留旧 actor 的 22 维输入、原 115 个参数、原 encoder/动态状态/生成头、文本只读 c 路由、完整 5 菜单、D16 Hamilton 采样器、费用、质量函数和原 32 floor。新 residual 为独立的 5×20 无 bias F32 参数 W，100 词均为正零，旧 checkpoint 不拼接、不覆盖。

根节点直接调用原 `base.policy(h, 2, mask)`。对已公开执行一次 refine 的后继节点，令

\[
\phi=\operatorname{concat}(\operatorname{onehot}_4(a),\ f(o))\in\mathbb R^{20},\qquad
p=\operatorname{softmax}\{1.5\tanh[\operatorname{linear}_{old}(x)+W\phi]\}.
\]

a 是已经公开执行的模态动作；o 是该动作实际发出的 UTF-8 / PNG / WAV / AVI 字节；f 是旧 codec 的 15 个分块均值及 1 个有效位，并通过旧 `h0.new_tensor(feedback)` 转成实际 F32。接口不接收目标质量、目标字节、packet ID、私有创新符号或历史 lookup 索引。树本身仍枚举创新分支，但传给策略的新增参数只有公开动作与实际输出反馈。

原 `build_tree_text_memory` 仅做三处机械扩展：后继 node 增加两个参数、policy 调用传递它们、子节点从刚发出的 payload 传入动作与 observation。根默认参数为 None。原函数其余字节完全不变；在复制的模块命名空间执行这一个函数，未修改原模块文件或全局对象。

零 W 仍必须执行矩阵乘法、加法、tanh 和 softmax。禁止通过检查 W==0 而直接跳回旧策略；这种捷径会掩盖新增参数的反向路径。实数恒等式不能代替 F32 行为核验：有符号零、运算顺序与库实现仍要实测。

## 4. 前向等价验收

仅重生成新路径的 16 棵完整树，与输入合同固定的旧树原件比较；不额外重生成第二套旧模型树。每树 9 次策略调用、73 个叶子、76 个真实可读取媒体 payload。总计 144 个树策略调用、1216 个 head / emit / decode、16 次 initial、128 次 advance。

逐树保存全部新 payload 原字节及完整记录。比较内容包括：全部状态与策略 F32 原词、整数 counts、叶整数质量、公开历史身份、后继关联、生成头身份、反馈原词、payload 顺序/偏移/长度/内容、质量分数、费用与 reward、结构完整性。额外独立比较每个新 bundle 与旧 bundle 的原字节。

只允许四类明确的记录差异：新 actor 的 `source_record_schema`、新增 `actor_route`、描述新输入的 `markov_state`、输出 bundle 的文件路径。前三项必须先精确匹配本轮固定值，才投影到旧值做其余字段完整相等检查；不能删除其他字段绕过比较。

每个后继策略 frame 还必须与旧原件相同节点的公开动作、旧 feedback_f64 经实际 Torch 转换后的 F32 字和实际消费的 20 特征逐字相等；新残差数值为零。根必须标记且执行原路由。pooled 整数 law 的 `interval_input.json` 字节、严格 CE 区间 JSON 和 fixed-mu content JSON 全部相同。

训练域的原 32 floor 以新完整树自身 law 重新计算，必须全部通过且与固定旧树的全部 slack 完全相同。质量阈值不重设、不放宽，没有浮点容差。

## 5. 四次梯度连通性探针

只使用第一个训练 context P06_02 的固定后继节点 1、3、5、7，分别覆盖 text/image/audio/video 的已公开动作。只执行 4 次策略前向和 4 次 `autograd.grad`，不执行优化器、不写入参数、不累加 `.grad`。这些节点由冻结索引选定，没有观察梯度后重选。

每次调用与生成树相同的 `model.policy` 启用路径，在 `torch.enable_grad()` 中求连续 softmax 的第 0 个概率对 W 的导数；输出概率原词仍须等于旧节点。梯度形状为 5×20、全部有限、最大绝对值严格大于 1e-8，并与使用同一次前向的 p、tanh 值、实际 F32 特征构成的局部解析式比较：

\[
\frac{\partial p_0}{\partial W_{rk}}
=p_0(\mathbf1_{r=0}-p_r)\,1.5(1-t_r^2)\,\phi_k.
\]

比较最大绝对误差不超过 1e-6；这是两个 F32 运算路径的数值一致性检查，不是用有限差分估计跨 Hamilton 边界的效果。保存全部 400 个梯度 F32 词、前向词、输入词与误差。新 W 始终为原 400 个零字节，旧参数无梯度且 checkpoint 原字节不变。

**本探针不声称得到离散 D16 law 的梯度。** 固定生成器时，Hamilton 分配后的实际目标在参数 cell 内是常值；连续梯度只能证明可训练分支已接通，不能替代后续有限跨边界提案、真实 F32 全节点复放及原 floor 验收。

## 6. 固定工作与资源

| 工作 | 完成时要求 |
| --- | ---: |
| 完整树 | 16 |
| 树中的策略前向 | 144 |
| 新增反向探针策略前向 / backward | 4 / 4 |
| 总策略前向 | 148 |
| 媒体生成、emit、decode | 1216 各一次 |
| bank 输入及目标 decode | 128 |
| 优化器步、参数更新、候选提案 | 0 / 0 / 0 |

冻结运行环境为 desktop 现有 Py3.12.3 / Torch2.14.1+cpu；解释器 SHA 为 `665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a`。已有 probe 与旧 actor 实验确认该入口实际可用；这不表示本轮已执行。runner 每次实际核对版本、解释器、cgroup，并显式设置及读回 intra-op=1、inter-op=1。单核 affinity、最多 1 CPU、2 GiB cgroup、nice 至少 15、确定性算法。原全局 Torch RNG 保持不变。

CPU soft/hard 为 840/841 秒，工作 wall 840 秒、结果发布 wall 900 秒；外层 launcher 另以一次有界 child 调用强制结束并保留终态。每文件最多 4 MiB、总输出最多 64 MiB，保留 512 KiB 失败发布空间。无 GPU、无依赖安装、无网络模型下载。先与 runtime 确认 desktop 重工作串行窗口。

冻结命令形状为：

```text
<fixed desktop venv>/bin/python run_zero.py --assets <already-staged-212-assets> --output <fresh-run-directory> --frozen-commit <ROOT-published-science-SHA>
```

科学代码冻结后，运营准备器及唯一 prepare/science key 另外固定。网络或进程状态未知时仅按原 key/原 job 查询，不更换 key 重跑科学任务。正常失败原样保留；如需修复，必须新协议、独立目录和新冻结，不能覆盖这轮失败或改预算来获得通过。

## 7. 输出与结论边界

保留完整 16 树与 1216 payload、两组 law/CE/content、所有 148 个实际策略 frame、4 个梯度原词、训练资格记录、输入/源码身份与后置检查、资源实况、`RESULT.json` 和完整 artifact manifest。任何异常尽量发布已记录 frame 和失败 traceback；外层保存硬终止或发布失败的真实进程结果，不能把无结果当成功。

只有所有条件通过才输出独立 `qualified_zero_residual.f32le`（400 个零字节）和 `ZERO_COMPONENT.json`。它是已核验的接口初始化，不是训练得到的新权重、已接纳的改进模型或可部署模型。保持旧 checkpoint 及其 functional identity 不变；新接口身份必须与旧身份区分。下一候选训练的预算、方向、参数边界、训练选择→开发观察→完整再生成验收，必须另行冻结后再执行。
