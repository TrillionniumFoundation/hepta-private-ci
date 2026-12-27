# 正式结果收集清单：源码静审

本清单不读取正式E，不导入科学模块、不执行案例。V3的ACCEPT接线错误及取消原件另行保留；下面是应核条件，不是成功预测。

原V3输出根：/home/qian-qi/hepta-cell-fcf2-learn-a4-b2-study-20261223-v3/
新V4尚无正式输出根或GO；不得把旧结果改名。

## 原件与闭合门

| 根下实际路径 | 核对条件 |
| --- | --- |
| ORIGINAL_ADMISSION.json、原inputs/GO、h request/terminal | 同study/source88/原A2来源636及ELF616/租约；h实际authoritative exit0、完整持久、无timeout/cancel。缺失不得推成功或0调用。 |
| SCIENTIFIC_RESULT.json、CONTROLLER_TERMINAL.json | scientific的PENDING只是已写；controller完整、最终共享预算门、h真实成功须合取。 |
| CHAIN_EVENTS.json；units/a0.s0至a6.s7/GENERATION_{1,2}_{RECORD,EVENT}.json | 56固定arm-seed、112唯一有序闭合。闭合包括拒绝/失败，不能等同112次采用。 |
| E_RELEASE.json、E_RELEASE_EVENT.json | 唯一释放，在112闭合及无未决/资源违规之后；56单位均有计入共享后的正余量。curator导出ID/hash不等于learner已解封E。 |
| units/a*.s*/RETAINED_STATES.json、E_SLOT_{0,1,2}.json、E_ORIGINAL_SLOTS.json | theta0/adopted1/adopted2完整head与原payload相等；相同head仍须三套独立调用；未采用candidate不额外跑E。 |
| units/a*.s*/phase.*/PHASE_BEGIN.json、ORIGINAL_PHASE_RESULT.json、COST_PROJECTION.json | 原reservation/调用/成本一一对应；UNKNOWN/缺行/投影失败不能算0或允许替换。 |
| units/a*.s*/a2.*/INVOCATION、CALL、RESULT、CURRENT、journal/witness、SELECTED_HEAD.bytes | 逐原件核Reader score=committed axis0，同原head/current/clock/deadline/operation；摘要或caller自报不替代原件。 |
| COST_RECORDS.json、GROSS_AND_SHARED_COST.json、MEASUREMENT_OVERHEAD.json、ACCOUNTING_SCOPE_B1.json | gross与内部phase/child时间嵌套；历史raw-to-result仍null，不能被本轮成功覆盖。 |

完整结构：112 GENERATION_CLOSED + 1 E_RELEASED + 168 E_RECORDED =281事件；release ordinal=112。每slot固定E行数N时，E Reader=56×3×N；本次预备catalog N=445则74760，按实际固定catalog核而不补造原件。每slot7块(64×6+61)。完整envelope=8 bootstrap+56两代+56 E=120；部分运行不能补齐。

## 指标与解释

subject×class组等权Brier/accuracy，不以池化窗口均值替代；窗口不是独立重复样本。采用为Brier严格改善>1/512且accuracy下降≤1/50；score≥Q/2为正。训练半平方不能替代报告Brier或门槛。

每臂固定8seed。任何缺完整E链，该臂跨seed均值INCOMPLETE，不从剩余seed算完整均值。double_accept要求两代实际ACCEPT；frozen的NO_UPDATE不计成功。descriptive_chain_success还须≥6/8双采用且两段E平均Brier gain均正；这不是显著性或独立多数据集证据。

七臂是frozen、hia_local、reverse_mode、box_lsq、two_sided、last_row、shuffled_credit七种固定参数更新方法，不是七类细胞。它们仅改25个V/local/bias，24个Q/K、编码、共享T1normalizer、注意与任务形状固定。reverse_mode对affine surrogate做AD，非完整网络BPTT；BVLS是连续box数值解后唯一格点投影，非离散Reader全局最优；HIA eligibility不是整数程序精确导数。两代采用和next-use仅支持固定特征族内候选改进/有限方法比较，不证明规则自身进化、通用预测或真正RSI。

结构报告自身把runtime provenance、cost、RSI自证项设false，须与实际原件分别审核。现有summary给各臂链式gain；主比较adopted2 vs frozen/box_lsq还须从完整原E metric按同seed/同subject形成配对表，不能只比较double_accept或均值排名。

## 费用恒等式与嵌套关系

G_i=一个unit不重复envelope.gross_active_ns之和，失败只给原lower bound。S=本轮initial_shared加不重叠shared interval。每unit硬门：
56×G_i+S≤56×1200000000000。
全研究科学时间=ΣG_i+S；不得把S重复加56次。准入ceil(S/56)只是保守纳秒扣减。

完整、同clock且首尾连续时，核ΣG_i+S=最终科学marker−本轮prospective origin。再加controller.measured_metadata_elapsed_ns一次，应等于observed_through−origin。最后≤8192B terminal写出仍在未观测尾部；h realtime span不能填成单调科学时间。

- whole_unit_gross_active_ns累计值不能逐事件相加，只加增量gross。
- phase active、A2内部time、native/solver子任务wall均包含在gross；可分解，不能与gross再加。
- MEASUREMENT_OVERHEAD.wall_ns只是terminal.measured_metadata_elapsed_ns的较短前缀，不能两者相加。
- Reader/native从原cost取exact或lower/upper/reserved；顶层result、逐CALL、ledger及checker是同次工作，不重复计数。source_rows/attention_pairs是逻辑工作，不是新增Reader/native。
- RSS用可比范围的max，不求和；retained_output_bytes为递归逻辑存量，不是累计写入，不跨phase求和；physical写入未知仍null。
- 本轮prior_shared是B1条件口径的新setup。旧B1/B2/V3失败和资格的已知部分/未知尾部单列history，不声称全历史raw-to-result闭合。
- 另核每代training Reader reservation≤1024，不能只看top status。

保留CANCELLED/FAILED/UNKNOWN、未开始、正常数值拒绝的区别。本次接线错误造成的NO_ADOPTION属于实现故障，不是学习方法负收益。
