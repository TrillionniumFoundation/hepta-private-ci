# 四模态源接口与执行边界

## 已实现的入口

| 模块 | 入口 | 作用 |
|---|---|---|
| modal_actuators | zero_owner / make_owner / forward | 新16140词owner，实际current composed→一个模态完整缺失区，保留previous-output carry |
| modal_actuators | pullback_continuous | raw head、重用slot、连续residual的局部VJP；readout可延迟聚合 |
| modal_execution | prepare_root / common_static / static_subsets | 原400状态、完整四头、四个同源root actuator、16静态子集 |
| modal_execution | paid_branch / emit | 实际16次q.step→末状态→head/actuator→四个实际codec payload |
| modal_execution | pullback_paid_physics / pullback_common_static | 实际physical carry；共同root合并后一次readout，不擅自initial/input reverse |
| visible_modal_critic | forward / soft_policy / pullback_log_policy | 可见22维、115参数；独立policy identity；固定生成图的控制梯度 |
| modal_path_budget | view_from_actual_prefix / allowed | 实际prefix工作差和单路径资源上限，离线枚举另账 |
| modal_finite_table | generate_row / close_cohort / TargetRelease / score_released | 192完整payload先封口，再目标与原精确硬评分 |
| modal_native_adapter | ModalNativeAdapter | 新root-only四动作conditioning，原C0算术，fresh handle |
| modal_finite_objective | evaluate_row / aggregate | 8 LINEARIZE、全局NDU/外部CE/16static及各自policy seeds |
| modal_proposals | propose | 所有新11块同时有界投影；raw与projected都保存 |
| modal_study | run | 已准入public/owner/fees/reader/adapter/retainer上的完整单endpoint核心 |
| modal_error_contract | whole_box / node_error / pre_entry_decision / interval_endpoint_gate | 精确Fraction充分条件；不认证调用方自行声明的误差区间 |

搜索顺序为source、vendor_flat。11新模块与20份完整原字依赖均已AST/compile-only；没有候选导入或数值执行。旧objective仅复用_ce/_context/_step_record，不调用其旧Tree/evaluate_actual入口。

## 固定数学矩阵

N2、每行root+8 signed paid实际状态、16 root静态子集。合计48 bundle/192payload；1491次Recorder.call是成功路径源码计数，不是所有Python/机器指令总数。input/initial各2；readout/head4各18；actor/kernel各16；q.step256；actuator24；critic/policy各2；serialize192；generation decode/visible各192，评分再次decode/visible各192。native LINEARIZE8、VJP0、FD0、encoder0、compile0。

显式新scalar multiply=1700278+4794(k0+k1)，add=1789830+4794(k0+k1)，0≤k_i≤4。旧算子内部FLOP、复制、摘要、stencil、验证、target reader IO和native protocol不能由此记零。完整工作推导见STATIC_OPERATION_COUNTS.json。

## 费用ABI

每行fees严格含static_total[16]、terminal[4]、current[4]、dynamic_root、critic、resource_policy_sha256、old_fee_record_sha256、hardware_time_calibrated。五组数值为显式Fraction。两行copy费用可不同，价格规则与原费用来源必须相同。

terminal在child进入C0前；current在C0后；dynamic_root仅从continuation扣；critic从所有routed结果根部扣一次。当前Stop固定mask15，必须支付实际共同root四残差的完整费用，不能套只计算较便宜subset的价格。

旧单位1/2000、base6/7、Emit9、Refine16tick18、setup1/1024、visible copy1/2^24和已存extra-root F64字绑定tb2_contract/tb2_objective pins。新价格合同必须逐项写明宏费用外的额外操作和扣费位置，避免双扣或漏掉共同root head/残差准备。名义有理费用与实际F64乘法词分别记录。

尚未给I/A/V或critic编造已标定硬件tariff。新增规范性价格须先冻结并正式准入；字段缺来源不能启动科学。代码的费用字典验证不是宿主权限批准。

## 后续包装需要关闭的门

1. 真实旧23块、kernel、observed/F32 embedding原字恢复，完整owner/input身份；仅新增参数允许明确初始化。
2. 新Frame/OutputState/Owner/critic/actuator tape的bounded typed retention/reader、不可变NPY缓存、finish/close及streamed归档；不能重复T2大owner复制问题。
3. 真正durable receipt。group append未同步不能标durable；全192payload必须完整读回才调用新目标reader。
4. 新cohort/source/exposure/目标descriptor/payload及operator staging IO绑定；不得以任意callback或伪造旧Tree越过目标门。
5. 正常宿主、资源、源码发布、完整成功/失败及返回合同；当前AST不是科学通过。
6. 具体方向生成器、有限hard-NDU训练、独立优化Direct及其完整预算。父代理已要求在独立v2/runner实现，不改11核。

## 后续数据规则

P17_01/P37_101及整个participant继续保留既定前瞻评价，不能因当前Stop结果转作训练。P25/P30历史负结果保留。新训练只能按已经暴露development元数据的预定输入身份规则选，不先读新目标、media、embedding或质量。

当前下一片的metadata顺序提案为range development已用0/1之后的固定ordinal2/3（P18_08、P31_06）。这是development扩展，不是fresh holdout；来源仍要完整绑定。whole annotation CSV的历史访问边界照旧保留。

Source实现≠科学完成；AST≠梯度资格；普通F64endpoint≠完整实数/IEEE证书；有限菜单最优≠全网最优。Stop是合法结论，动态必胜不是成功条件。
