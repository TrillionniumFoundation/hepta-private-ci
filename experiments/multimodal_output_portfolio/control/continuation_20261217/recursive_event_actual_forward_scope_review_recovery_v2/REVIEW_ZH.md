# 实际 T 的 forward 范围：恢复版静态审阅

## 明确结论

冻结的 recursive_event_promise_real_tree_v1 使用已保存的四模态 encoder embeddings，对每棵条件树重新运行小型 adapter 的 model.initial，再重新运行生成 head、状态转移和 codec。它没有新调用完整大 encoder，也没有直接读取保存的 16 维 initial memory。准确表述是：**固定 encoder embeddings 上的小模型实际条件 forward，以及原物理输出、状态和概率 law 的全字一致性核验。**

本稿是环境重建后重新成文的恢复版，使用新身份。旧 REVIEW 7,668 B / Git 2b80ccb9803e0a12909ff5a2ad4deb39cf0d73ab / SHA256 0cd4ec8577468166fb0aed4540fd4d20a9de34ab8fc05a48113f64ee33fbce85 未创建远端对象、读取返回 404；本稿不冒充旧稿全字恢复。模型科学源码仍保持固定原字节。

## 1. 输入来源

worker_helpers.load_bank 验证固定 bank、参与者划分、输入/target 字节及各 modality 损坏规则。选定八个 training packet 后读取每包 12,288 B embeddings，将 3,072 个 F32 words 组为 (4,768) 张量。它检查有限值、每行单位范数点值及输入 SHA/embedding SHA 绑定。

forward_record_sha256 在此只是格式正确的历史记录摘要，没有重跑 encoder 或认证外部 producer。receipt 明写 encoder_forward_reexecuted=False、encoder_producer_authentication_established_here=False、original_video_content_rechecked_here=False。字节绑定不等于原始视频/encoder 来源重新认证。

八个 packet 各四种输入和四种 target，共计划 64 次 codec decode；这些是样本接纳，不是模型生成。

## 2. initial memory 重新生成

实际 build_tree_episode_column 直接执行：

```python
h0 = model.initial(embedding, mask)
c = h0.detach().clone()
```

NeuralMedia.initial 对四个 768 维 embedding 分别计算 tanh(A_m e_m+b_m)，乘 modality mask，再拼接四个 4 维结果，得到 16 维 h0。A_m、b_m 属固定 incumbent checkpoint。每棵树调用一次 initial，22 棵条件树计划 22 次。因此 adapter 是本轮实际计算，h0/c 不是直接从保存树载入。

clone 的 c 在树内保持不变。每次 emission 验证 c 的 F32 words，然后 decoder_state = c if mode == 0 else h。文本 head 使用初始 memory c；图像、音频和视频 head 使用动态 h。不能把文本也描述为始终使用当前 h 解码。

## 3. 新 forward 的范围

每次 emission 调用 model.head，随后 codec emit、decode、feedback。第一层各动作两个符号分支，基于实际 decoded feedback 调用 advance 得到 h1；第二层继续实际 emission。新生成完成并评分后才与保存图全字比较；保存 payload 不替代本轮 head/emit。

固定完整树有 76 payload、9 policy node、73 leaf、127 事件。下表为源码要求的成功调度，只有科学任务正常完成且全量收取后才可称观测计数：

| 调用或对象 | 成功时预期 |
|---|---:|
| 新的大 encoder 调用 | 0 |
| 小 adapter initial | 22 |
| head / generation decode | 各 1672 |
| advance | 176 |
| 参考 NN policy | 198 |
| controller act | 990 |
| terminal/leaf | 1606 |
| BEGIN/ACTION/OBSERVE/TERMINAL 事件 | 2794 |

每树 head=4+8+64=76、advance=8、policy=1+8=9、act=5+8×5=45、leaf=1+8+64=73、event=127。不能将这些数混成 22 次完整大 encoder 推理。

## 4. 参考 policy、operative counts 与 promise

每个 node 新调用原 NN policy，记录概率 words、原 Hamilton counts 和同 public history 一致性。但实际 operative counts 来自 persistent episode column 的 adapter.counts；本次 NN counts 是参考观察，不是本轮重新优化产生的在线策略。

promise metadata 进入事件记录和公开 evaluator view，没有进入 initial/head/advance/NN policy 的实参。为事件附上递归 promise 不等于运行在线 NDU optimizer，也不证明模型通过 promise 训练。该执行没有 BP、optimizer step 或参数更新。

本次仅计划 hidden_J + unknown_preaction_error_rate 的一组 22 棵实际条件树。四种保存 view 是先前菜单/证据范围，不能称物理 forward 重跑四次。预先接纳两个 catalogue 和区间重算不增加物理时间步；生成过程内递归 evaluator 调用数为零。

## 5. 模型和输出尺度

模型总参数 827,123，其中 generator 827,008、policy 115。完整 full677d、bank、物理 graph、payload、h、p、count、leaf、law 仍按冻结合同全字比较。

当前 codec 是小尺度验证载体：文本由 64×257 head 产生有限 UTF-8 token；PNG 为 32×32 RGB；WAV 为 16 kHz 单声道 16,000 samples；AVI 为四帧 32×32。这个固定例子不构成训练完成的全模态大模型。

没有新 entropy source 调用。未知 preaction error rate 的条件 law/promise 可以表示，但随机源独立性、均匀性、误差率和收费未验证，actual_preaction_source_cost=None。不宣称部署、泛化或全局最优。

## 6. 当前状态与审阅边界

据 ROOT 原任务观察，纯数据 stage 1a2931eff23-774e-c2a4 正常 exit 0，STAGING 75,892 B，准备 107 文件/12,102,384 B；没有模型执行。环境文件读取曾两次 MCP 超时，ROOT 按原 task 精确路径继续恢复，完成 stage admission 前不会启动科学 T。本稿成文时 science 尚未启动，所有 forward 计数仍为条件于成功的计划。本静态审阅没有 H 调用。

原 Torch c1b8 是另一个只查询保存节点的任务，encoder_initial=0，最终失败且 policy 0。它与此处计划重新计算 adapter/heads/advance 的 actual T 分别报告。

promise_tree_caller 顶部“not called by any frozen runner”是过时注释：新 runner 确实调用 cohort 的 build_verified_cohort，再进入实际树链。本审阅指出注释过时但不改冻结源码。

环境重建前已全文审 runner、cohort、T、promise tree caller、promise adapter、codec；model/worker 已审实际依赖的完整函数。重建后从 STAGE_INPUT.expanded 原 base64 载荷复核字节身份，重读 load_bank、initial/head/advance、实际 tree emission/node/action/terminal 和 runner 调用入口。源码 pins 与范围见 DEPENDENCY_PINS.json。不增加 main 全仓覆盖统计，不执行/AST 解析/导入科学源码。
