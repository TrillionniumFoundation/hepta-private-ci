# KL V2 实际原件的独立只读审计器

当前源码只作AST/compile检查，尚未执行reader。固定producer为Colab入口V2（63457 B，89c0c229…）；V1入口失败原件仍保留，不被该审计追认为成功。

命令：`python source/audit_saved.py --binding ACTUAL_BINDING.json --output first_readback_v1`。binding中实际文件必须由root提供；模板null不是准入值。archive、script_stdout和script_stderr均需完整bytes/SHA。stdout是实际脚本stdout完整原字，不是CLI摘要或重新格式化receipt。正式provider正常终态由root独立验收，reader不根据ZIP存在猜normal成功；可附最多8份正常控制原件，完整核pin并列入报告。

审计完整ZIP安全成员集、全SHA/CRC/EOF、FILE_MANIFEST、源前后、全部journal逐行SHA/typed roundtrip、所有request/return/exception与CALLS索引和原始计数。把保存的exp/log返回作为**已存在数据**，独立核参数和原件对应，再用有理区间四则重算prepare域、全部point值/导数、显式候选primal与30个已保存grid primal的算术；没有重新调用exp/log级数或数值候选。

五个优化返回逐项重建划分树和连续覆盖，使用保存point端点重算每叶Taylor上界，检查负K的内部极值、全域上界、明确有理p及实际gap。核54/47/7、3/3/3/3/5形状、1..5接口域及6动作拒绝、同值解析恒等式、实际heuristic差、cash shift，核C07首完整点与failure_prefix先于异常。所有生产check原行均全读，但普通审计check另计，不伪装成新增科学实验。

只读量上限：ZIP28MiB、解压原件25MiB、journal16MiB、≤64成员/20000原记录。自身90/100 CPU、120s读核＋最多15s收尾（总135s）、512MiB AS；≤150000条普通检查，各审计输出≤16MiB。所有写入只在新owned审计目录，create-only，原ZIP/normal/source不修改。若门失败，保留已完成检查和实际错误；没有重跑或自动恢复。source和binding前后再核。首次读核错误与后置保全错误分开保存；目录同步失败不会记成功。原控制中的浮点耗时仅以diagnostic F64十六进制词投影，不作为科学有理输入。

该审计验证保存证据和显式有理恒等式；不独立重新计算超越函数，不声称原Backend的IEEE图证明，不读取B2/模型/目标，也不访问H/Git/云。

另对每个已保存优化返回应用固定先验梯度定理：从原a区间计算保守gamma、返回p的风险倾斜区间；仅gamma>0时给KL(p_hat||p_star)、分布L1及梯度L1上界。整数isqrt只给该保存值表达式的有理向上平方根，不重算超越函数。gamma≤0的三个保证字段为null，不填0。本项是结果后只读定理应用，不增原科学案例。
