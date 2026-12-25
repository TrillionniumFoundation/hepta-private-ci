# Raw-F64 96 字段 actor A 组：独立静态审阅

完整读取四份候选及旧 quantization/guarded_actor/prepare_profiles 的相关源码，核对候选清单6d95fc3e…，三份Python做AST解析。未发现本范围内的确定源码错误。未import、构造Core、读profile参数、生成fixture、编译或执行；不能写成原生资格通过。

验证顺序是input长度→output长度→全96有限性→连续域→used→one-hot→remaining快域。任意lane的NaN/Inf优先于所有有限字段错误。原visible_input的h范围、非负token/image/used/confidence、state末三项零、blind前90及末三项零均保持；blind跳过one-hot。±0在原浮点比较中都等于零，新位域验证也都接受，转换后为i64零。

remaining先满足有限性，但跳过其它连续域检查；所有used/one-hot约束成立后才检查|r|≤1024。因此只有合法有限r超快域产生16，不能将其它错误混作正常F64回退。ABI层的extent/null/alias拒绝先于这些Core状态，仍须后继真实loader资格核对。

normal数满足m∈[2^52,2^53)、r=1075−s−E；合法|x|≤1024使E≤1033，s20/s24下r至少22/18，协议的≥14是安全弱界。r≥54必小于半整数；r=53仍进入round分支，准确区分恰半与大于半。余数/half及奇偶判断实现ties-even。最大|q|≤2^34，checked u64→i64和取负安全。subnormal与±0直接返回零；合法round分支的所有shift均小于64。

retained_profile先固定旧prepared manifest全字节哈希，再绑定完整profile文件的字节数与SHA。s/t、D、W/b、误差和阈值均包含在该绑定中，不只是绑定actor名称。候选重新检查系数域、输入量化箱、三列绝对和界；本次没有重新读取真实18份profile或替代既有权重审计。

|b|+ΣQ|W|≤2^62−1覆盖每个乘积和任一顺序前缀，三列score差最多2^63−2。被mask字段的q严格为0，即使对应系数很大，产品仍为0；代码不跳过这些乘法。共同bias尺度保持旧合同。

两个入口先完成96个内部RNE调用。actor再完成全部三列dot，之后才写三项；diagnostic也先得到全部q再写96项。已声明拒绝分支没有store，输出长度与最后一次store边界一致。此结论依赖调用期间输入不变、有效独占缓冲区及固定Core操作语义；后继loader必须落实这些条件。

固定编译器的call/resource lowering由root另行复核，本审查不把其结果冒称为自己运行或验证。内部资源参数helper、whole-vector接线、真实status/完整buffer不变性与外层退出仍须发布冻结后实测。没有速度、全域旧F64动作等同或新质量结论。
