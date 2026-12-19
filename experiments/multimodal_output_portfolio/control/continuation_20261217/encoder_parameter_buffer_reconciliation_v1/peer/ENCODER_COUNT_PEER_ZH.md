# Encoder 参数 / buffer 计数独立窄审
结论：PASS_DATA_ACCOUNTING_SCOPE。可关闭旧“API 比运行参数多 24”作为缺失参数的计数疑点；不声称已核 API 的上游筛选算法，也不外推模型性能。
对象：ROOT交付2ff63c2546ffdc0d4fd0933ec383762db7afbc96；固定模型revision f9972ac22e696a105c482202646979e33e4b5a1e。
审阅者 runtime_compute_v2；仅Git原字、源码静读、独立JS字节/JSON/整数对账，0H、0模型/候选/AST/import、0ref。
1. 包内16件均完整取回并独立核Git blob、已声明bytes/SHA；未运行ROOT的verify_header_counts.py，而是读其全部45行并另写纯数据核。
2. 五份native原件包含8-byte长度与4块正文，canonical base64、每块SHA、同path/size/version、连续offset及完整头原字全核相等。
3. 固定version为2050:56816787:1488915288:1797625439296855404:1797625440841802063。头区间[8,171304)，171296B/SHA e946873673d8849bb96c1c32e0ef01b6608cc2d5c4af56c487b26a4676c34294。
4. 独立JSON读取器拒绝任意层重复key及尾部数据；全部1376条tensor逐shape/dtype/offset检查，全部BF16，shape为非负安全整数，元素乘积用BigInt。
5. 所有tensor区间连续且无重叠；payload数据1488743984B，8+171296+1488743984=1488915288B，与native原件和历史权重文件声明相等。
6. 文件元素总数精确744371992。24个language_model.layers.0..23.layer_scalar均shape[1]、numel1，不是宽度24的单张量。
7. 480个audio clipping标量精确对应12层×每层10个ClippableLinear×四后缀input_min/input_max/output_min/output_max，无漏组/额外层/重复行。
8. 每层十组为两份feed_forward各2、lconv1d的linear_start/end、self_attn的q/k/v/post四组；与Gemma4AudioLayer组合和构造器一致。
9. 独立产生的24+480完整分类行，含name/shape/numel/start/end，逐行与RECONCILIATION.json的504行完全相同。
10. 因而744371992−480−24=744371488；历史API744371512恰为744371992−480，且API−历史model.parameters()=24。
11. 已读固定EmbeddingGemma2源码0a3a1b0d中EncoderLayer完整定义及TextModel构造：layer_scalar=nn.Buffer(torch.ones(1))，按config.num_hidden_layers=24实例化。
12. 已读Gemma4固定3361c3de的ClippableLinear完整定义、AudioAttention/FeedForward/LightConv1d/AudioLayer/AudioModel构造；四clip均nn.Buffer，audio use_clipped_linears=true。vision clipping=false、standardize=false，不能凭其另有条件定义虚加buffer。
13. 已读PyTorch参数模块052f16b5的Parameter与Buffer定义、文档和__new__：Buffer不属于model parameter，默认persistent=True；Parameter与Buffer角色分开。未执行该模块。
14. 原worker35303f37的identity/assets/main/收尾计数语句实读：parameters=sum(p.numel() for p in model.parameters())，没有requires_grad过滤，因此本结论称“注册参数元素数”，不另称全部可训练参数数。
15. 历史result f93cf3ec确报744371488、12 forwards与完整load四诊断空；原worker的bytes/SHA/Git、固定API/config/EmbeddingGemma2定义源与实际result针相同。
16. 历史权重前后完整SHA均197a32965d4b1105faf060417baa899e193fb73cd401f42ec9295234d5553d79；本审阅只读取这些已保存测量与新头，不重读或重新hash整个1.49GB payload，不声明现时完整文件lease。
17. Gemma4定义源本次可明确解释clip角色，但不冒称它出现在旧first12十个逐文件运行时针内；其中EmbeddingGemma2定义源则确在实际针内且逐字相等。
18. API统计实现本包没有提供，故“它因何纳入layer_scalar而排除clip”仍未实现级核验；不能把24的算术吻合改写成已审API过滤规则。
19. 此差额有完整具名buffer解释，未见缺失24个注册参数的证据。闭合范围不包含完整上游程序验证、encoder训练、生成语义、多模态性能或总体NDU效果。
20. 独立170项数据/身份/源码关键语句核全部通过；这不是重跑模型，也不是对旧64forward数值的第二次测试。
源码实际阅读范围：EmbeddingGemma2 1–69、392–505、633–660；Gemma4 176–225、260–285、394–573、1891–1913、1980–1996；torch_parameter18–72及236–278；旧worker49–69、95–104、185–260、307–370。未冒领两个大型上游模块全文审计。
