# 新 8 固定生成的唯一请求（尚未执行）

科学源只使用 root 已冻结 7581f7a786372f26543de45f2ebab39d6fad2f9b 的七个原文件，逐字节未改。输入为实际成功 encoder v2 的 POLICY_INPUT_INDEX 与各 context/noise 包，完整 encoder manifest SHA052af1f12872732622ba2c975949cb15029303b728988c1dad3c6c811cfe94c2。encoder target 数组不会由 run_new 加载。

先前旧8-only拟合已在 root95a5dde9715957e275ef58dea984a33b2132ec99 正式冻结。随请求保存真实 POLICY 原件（Gitbec854909138f448796fbd55be4fbdf04bebfdf7，SHAfabca726ff6ebeec06a38b5260e038e107d0e8d9c3640bf27f1f8bc74c7ac274），不以规则manifest代替。launcher 在模型导入前验证head0为12×3、head1为12×2、60个系数均有限；用stdlib struct.pack('<60d', *head0_C_order_then_head1_C_order)独立计算真实字节SHAa0516ad2de34fcabdab133597c8c6a733cdf32db017075b8feeb4c44ceb6bc16，必须匹配后才继续。该检查不训练、修改或调用策略。

唯一新管理身份 ndu81f0-new8-generate-7581f7a7-v1，新create-only目录 /home/qian-qi/HeptaRuntimeTasks/ndu-new8-generate-7581f7a7-81f0-v1。外层660s、source600s、aggregate4GiB、CPU100%、nice15及原CPU float32环境不变；仍先核实际cgroup和venv。原encoder v1已正式future-fenced，历史未知费用单独保留且不视为0，不由本任务覆盖。

生成保留12cohort×(共享master14 + FINISH0/1/7共6 + Euler8 16 + Heun4 16) =624真实batch NFE /4992 sample NFE。每个k0/k1/k7单独观察文件、所有36checkpoint、312field、264accepted states、60端点与完整费用账本都按冻结程序保存。只生成固定反事实数据；不运行policy、不计算/打印quality、不重新训练或调整任何head。law的独立reader随后先冻结144份决定，才单独开放evaluation/未来审计包。

请求内的POLICY原件和全部源作为UTF8字符串嵌入；源码/系数SHA和入口参数在本地stdlib AST/字节检查中已核，未导入producer或模型。当前尚未process_start；root审完整精确请求后才唯一派发，unknown只调和原身份。
