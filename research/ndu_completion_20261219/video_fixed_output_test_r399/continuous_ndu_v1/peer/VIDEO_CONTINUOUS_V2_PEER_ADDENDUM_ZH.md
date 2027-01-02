# 连续视频 NDU V2 静态补充独审

范围：全文读 414 行 / 19363 B 的 video_continuous_ndu_v2.py，
SHA256 f7c211987e04359768470353c70bf5dad39f5bba5f8b4668e11af1c938efa7b7。
基线 V1 为9965 B / 3d5bed7005bda3c117d3048a5499fa495e73bfbd17180c326d0e8f061e7f0e12。
原理论与完整数学独审保存在 Git 7c411367df78ebe827eaebc6f571df4ea0e08fb3。
本次0 AST、候选导入、isqrt、求解器、像素提取、模型、H、CI或普通ref更新。

## 已接合的两项修订

1. solve(document,journal) 要求调用者提供空 dict。输入解析、实际残差、交付值、初始点、搜索与编码阶段均挂在该对象。
   每个 add_point 在 evaluate 前把 work 加入 point_attempts；成功点立即加入 history。
   RootBudget 在根域检查前挂入原 q，随后保存 scale、整数商、isqrt返回、平方见证和端点；
   失败保持 failed_phase 和明确截段状态的错误摘要。
   retain_fraction 先保存返回值再检查位宽；最终 prepared_result 在 encode 前已挂载。
   因此 encode 自身拒绝时，外层仍可读取原始有理对象和完整已挂载前缀。
   对本次读到的内部普通错误路径，未发现再次退回 V1 局部历史不可取得的缺口。

2. solve 实际读取并按512位原输入合同解析 max_abs_pixel_error，保存原 pair、观测值、r_px及精确比较布尔值。
   负值拒绝；非负但超过 r_px 时保持数值诊断，同时明确 POINTWISE_BOUND_FAILED_NO_BACKEND_JOIN，
   selected_delivered_regret_upper 与 delivered_optimum_minus_saved_upper 都为 None。
   比较通过时仍写 conditional_on_uniform_ieee_sequence=true 和 all_backend_equivalence_verified=false；
   没有把单点检查升级成全域后端验证。

## 数学与预算保持

全域支持校验、m=3Ea/2、根封闭、梯度双端点取 min/max、FW与强凹界、strict-sign bracket、
TARGET_GAP_REACHED / PRECISION_LIMITED / BUDGET_LIMITED 分类均沿用原数学。
此处的逐项 sum 重写保持精确 Fraction 加法结果；不是浮点次序变化。
原固定 w0、2^-40目标、40中点、48根帽、4096位受检有理数帽未改。
正常路径至多43个理想取点加1个保存交付值根；未计算任何新实际计数。
实际输入身份、完整像素来源与后端序列仍需 reader/owner 正常接合，本次未审它们。

## 外层仍须遵守的留存接口

失败 journal 可能含触发位宽拒绝的完整 Fraction。物理 owner 必须用自己有界但不重复候选数学位宽准入的 exact serializer；
不得为保存失败状态再次调用候选 encode，否则会再次丢失此前已经挂载的对象。
该义务不是追加科学菜单，也不应通过删除原 journal 或放宽数学帽来处理。
对非预期错误文字，failure_record 有4096字节前缀、原完整UTF8长度/SHA与complete标志，未声称全文消息已保存。
物理文件帽、聚合artifact帽、outer生命周期、序列化失败次错由后继owner审阅决定。

结论：V2 关闭了本审确认的两个 V1 接口缺口，未发现新增确定数学或控制流阻断。
这是静态源码结论；数值运行、根实际见证、收益和全域后端一致性均未由本报告声称通过。
