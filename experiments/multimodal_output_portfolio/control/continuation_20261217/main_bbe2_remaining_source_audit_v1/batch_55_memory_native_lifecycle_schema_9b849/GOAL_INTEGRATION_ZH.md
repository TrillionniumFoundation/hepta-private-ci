# B55：数值更新、恢复与多模态 NDU 主目标的真实连接

## 核心结论

本批有实际跨进程调用 Rust fast-memory 进行预测、在线更新与同源checkpoint恢复的 Python 消费者，也有完整的 ThreadManager 创建、交付、冷恢复和删除责任代码。它们处理的状态不同：MEM1 是合成特征和fast state，ThreadManager 是对话历史与运行配置。已读调用边界没有把二者接成“原始媒体encoder→当前模型数值初值→递归NDU→联合多输出→产品冷加载数值权重”的完整闭环。

此处限定本批和明确引用的已审消费者，不以局部阴性结论替代全仓结论。B43/B54已确认当前Python研究树每叶拥有完整四输出、最多两次refine、joint mean/min评分；不得再把它错写成只有四类概率。研究事实也不自动等于产品cell/HIA接线。

## 1. MEM1 的数值链确实存在，模型范围必须准确

| 环节 | 固定源码 | 实际支持与边界 |
| --- | --- | --- |
| 输入与资格 | environment.py，Git411a7f5cece0d9b58b9d19fcd788a0de61d8dc40，42–136行 | 16维固定生成特征、8标签、24个A/B source；版本、scope、live、Replay与generation资格。不是执行原始文字/音频/图像/视频encoder。 |
| native消费 | native.py，Gitfe58e9d8ffb27ead999e2555ed2e684ef19acf27，12–94行 | Popen真实Rust worker，new/predict/update/checkpoint/restore/reset命令。是实际调用代码，本批未启动。 |
| 在线更新与replay | run.py，Git5496ac8c66cf75673417e0c32d4db1e60262856a，learn/sleep/change_owner | 真实update调用、128次sleep replay和teacher混合目标；失效资格重新解析后重建。更新对象是fast state，不是当前多模态827123参数模型的联合encoder/decoder。 |
| 恢复 | run.py309–345；native.py104–126 | 读取同运行写出的state/witness，新native PID恢复并比较预测与working-state身份。Python owner仍活着，不能称完整owner进程崩溃恢复或独立外部来源证明。 |
| 结论约束 | run.py447–451、530–540 | frozen_model_changed=false、HOLD、NoUpdate；payload容量不是RSS，相同caps不是相同实际工作。 |

以上文件均位于 `scripts/memory_cell_mem1/`。七臂提供fast-memory/replay研究源码，但这里没有递归NDU loss，也没有将最终fast state作为当前多模态模型θ提交、准入或加载产品。不能由“有update命令”跳到已完成全模态训练。

## 2. 产品 ThreadManager 的冷恢复是会话状态，不是 tensor checkpoint

`codex-rs/core/src/thread_manager.rs` Git `4991575aa14fce78eebb5eb5623e555ceac994da` 全3020行与 `thread_manager_tests.rs` Git `fa2f72cf28a69402b743981b892802402d68dae7` 全3315行已读。

614–748行构造provider、ModelsManager、ThreadStore、MCP/plugins/skills/code-mode服务；1233–1376行恢复历史；1905–1922行load_latest_model_context读会话context。2431–2670行经Session::spawn传入历史、配置和服务。这些边界未读取并安装数值θcheckpoint。

资源责任有实际实现：2385–2429行独立owner task持有创建过程，用result通道和交付ack区分已交付；1950–2045行按身份清理未领取对象，New/Fork与Resumed持久历史处理不同；1500–1548行仅实际shutdown成功才移除匹配registry owner，失败/timeout保留责任。abort请求不等于终态。返回NewThread之后的外部caller窗口仍应看F49-01独立修复及原gate，本批旧源不能重新算修复已验证。

测试源码提供合法Notify、交付前取消、runtime替代、provider与capability root恢复等正常fixture；本批0测试，不能挪用ROOT其它版本工作树的运行结果。

## 3. 三种持久状态都不能冒称模型权重

- `codex-rs/core/src/thread_rollout_truncation.rs` Git `cdbde89414640a439bc704671acb9fbfcc248d80`：真实用户turn、rollback、terminal/in-progress边界决定历史截断；不是θ更新。
- `codex-rs/app-server/src/request_processors/thread_sections.rs` Git `6491b3bc78391419ceaed0c093bc6b6dae16d379`：ThreadStore UI分组CRUD、顺序和appearance；411行测试包含正常restart与archived成员解关联。不是output portfolio选择。
- `codex-rs/hepta-matrix-store/migrations/0002_matrix_sync_checkpoint.sql` Git `b0fe4101ff870e58d83c9dc57ade40b65d2f9eb8`：checkpoint是远端同步next_batch游标，没有encoder版本、θ或optimizer state。

未来数值模型checkpoint必须采用独立明确类型和加载器，不能把对话resume/同步游标成功当作模型恢复成功。

## 4. 既有owner/UNKNOWN可以约束执行，但不生成utility

完整17项automation与14项matrix migration把dispatch attempt、claim-time schedule revision、entered-use、终态观察、历史reconciliation分开。旧unknown保留，observer cursor不构成终态；Matrix0011保守处理旧hold，0012允许同一稳定transaction的实际entered历史attempt结案并清理active claim。进入I/O前的证明不等于远端效果完成。

这些持久责任可复用到未来NDU runner，SQL自身不计算utility、优化概率或求梯度。不能为了训练推进把未知科学任务写成成功或重复提交；数值动作选择和实际执行receipt必须分别成立。

## 5. qualification binding 不等于真实执行

`qualification/module-execution-dossiers/implementation_contracts.py` Git `8821a91d2418a2c4744ed1952f50d616e6fdd3d9` 全404行与5个相关测试完整读过：有小型数值参考、ideal-cart/回放/拓扑检查及当前源码/导出身份核对。bundle明确不能仅靠这些资料宣称consumerCallsitesProved或productExecutionProved；ALG-NDU-FBSDE包括canonical文档身份核对，非NDU数值后端调用。

COGNITIVE_STORE.sql Git `568d9069b9b8262b151616443fca4b7634c6baa1` 明示资格参考库。临时SQLite提交前后恢复测试与source assertIn不证明产品安装、native运行或全参数训练。HIA也应逐算子验证，不能由语言或primitive存在就声称完整模型lowering已成立。

## 6. 最小代码接点

| 接点 | 可复用代码 | 尚需实现/验收的边界 |
| --- | --- | --- |
| 原始输入→初值 | 研究bank/adapter、产品媒体/provider入口；MEM1有数值输入消费者形态 | encoder adapter声明原媒体、预处理、版本、mask、shape/dtype；缓存embedding如实标记。联合encoder训练必须包含实际参数与梯度。 |
| 初值→多步forward | 研究四输出树、最多2refine；native predict/update | 固定状态/机会核/停止/decoder反馈合同；encoder只有对未来转移和奖励构成充分状态才支持Markov表达，否则扩history/belief。 |
| 全局NDU训练 | 已有研究utility/adjoint、固定验收门 | 产品trainer直接消费同一profile、全受训参数和正确梯度；hard codec、连续代理、离散allocation语义分开。fast-memory更新不是全局NDU训练替身。 |
| 联合输出与预算 | 每叶现有四输出和joint mean/min；owner持久调度 | 动作改变何种输出/refinement/资源须明确；实际成本、预算状态、跨模态一致性与不确定性要可测。已有四输出不自动给Merton式协方差或全局最优性。 |
| θ冷加载 | native同源restore、ThreadStore生命周期 | 专用manifest/θloader，真实cold forward parity与失败不采用；会话、sync和模型状态严格区分。 |
| Hepta neuron/cell/HIA | 已审native kernel、typed owner和资格协议 | 同一输入/参数下逐算子核dtype、整型/浮点、gradient、跳跃成本及停止语义与支持范围；不能以接口命名代替运行证据。 |

这些是代码级剩余接点，不是本批新部署系统。原始源、每行范围与具体限制见SOURCE_IDENTITY_MANIFEST/SOURCE_READ_NOTES/COMPLETE_READ_LEDGER；前序B54 GOAL Git `05a6bc53d127c0eda98c2dad01dba5f25ced048f` 保留研究四输出与旧native/profile差异。没有重跑原研究，不把旧fixed-law upper套到fullθ。

ROOT已正式接收固定9b849的2693路径，receipt `4a08c4dfe5c15b23b0ec1d56351caf63de8eb7e0`。本批50增量形成候选2743，未提前算ROOT接受；124分类待原inventory合同不影响精确path/source阅读信用。DD25和当前main另行映射。
