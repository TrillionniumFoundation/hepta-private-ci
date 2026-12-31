# 固定85f：code-mode 协议与描述资源合同全文审阅

## 本批范围

固定快照 85f378d4738b655294ff3b31647a2817ba87232c。本批10件第一方源共83,753原字节，全部全文读取，含description.rs既有内嵌测试；每件原文、Git OID、size、SHA256、分段阅读范围与独立语义note齐全。未执行Rust、H、provider或测试。外置 *_tests.rs 不计本批全文。

父集为Root在552877460cf06c1cd4eb10125ee4c62c98266fc1接纳的1652/3898、remaining2246。父剩余数组原字身份380273 B /4ff3d45224df78ac3c7350705a8ab423b4781d2457f05ee6957f09ddbfecb43a，可由已接纳e2f3ffa…的MEMBERSHIP_DELTA接合。本包只携带十条精确delta和去重证据，不再复制整份父/后剩余表。拟剩余2236的完整JSON身份见MEMBERSHIP_DELTA，Root接纳前不自增全局覆盖。

## 结论

1. **错误与状态没有在这些wire转换中悄悄丢掉。** Execute/heap的有符号或机器宽度变化用TryFrom拒绝；Yielded、Terminated、Result和error_text逐字段传递，Live/Missing在WireWaitOutcome中保留。runtime.rs的显式From<WaitOutcome>才有意只取response，需按caller解释。
2. **默认预算、实际准入和收费不同。** 本批给默认yield/token值、每session可选limits和跨机器字段类型；真实host转换错误回respond，limits交给runtime。既审provider默认会拒绝不支持的非默认limits。这里没有实测token结算、物理费用账或NDU联合law，不把“传过字段”写作“已完成费用闭环”。
3. **媒体URL不是encoder。** Text/Image/Audio结构完整传递；image detail缺省None，声明默认High。文件没有读取媒体bytes、训练权重或encoder初态的运算。也不因这些类型没有Video就否定其他视频入口。
4. **既有资源门应保留精确域。** WS codec先限64MiB帧；gRPC标识256B与64filters由其实际validation落实；协议SessionId只判非空。不能跨入口混用或据Map/DTO缺少另一限制就武断判正常caller泄漏。
5. **schema渲染已有实质限制。** 每路径ref展开2、总ref32、最终schema16000B、累计render字符串64000B，并有literal/description/property预检与nested-id处理。不重复报告这些已存在的保护为缺失。
6. **仍需caller界定的资源范围。** 属性collect/sort、ref siblings深拷贝、pointer输入分配不由字符串工作量门完全覆盖；description汇总多个tool也不自动继承单schema上限。现仅记录可定位事实，未核当前main或完整上游准入，不能升级为已证P1/事故。normalizer不单射，同样需核实际registry collision规则，未在这里推断权限问题。

## 真实接合及限制

完整support原件已在68de9c/e2f3f前包，不重复计数。SUPPORT_REFERENCES给精确member和hash；本轮复核host::handle_request、provider默认limit拒绝、grpc validation及frame先限长关系。未审生成proto结果就不把grpc/mod.rs或build.rs算全部gRPC执行资格。build.rs走vendored protoc并传播错误，仍需正常构建实际验证。

description.rs的长API说明是被审源码中的数据；parse_exec_source检查第一行pragma及安全整数，未承诺运行时间/费用。其inline测试全读、0运行。json_schema_types为展示TS的近似renderer，不是取代真实tool JSON验证的执行器。

当前研究分支双错修复已由Root另推71c08d11c48ad724c7e931c965c413ca21a23ac2，正常门UNRUN；本批fixed85信用不迁移到该新头，也不重复其support。固定448/c43请求和未知读取身份不改。Library仍因offline本地staging待办，Git封存后可完整恢复；不得把未上传说已存Library。
