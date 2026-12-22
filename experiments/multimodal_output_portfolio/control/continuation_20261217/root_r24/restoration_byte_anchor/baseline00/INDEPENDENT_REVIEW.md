# R1 baseline00：完整实际原件独立复核

结论：通过本次已冻结 adaptive_vertex、beta=0 基线的实际交付与精确数学门。没有发现阻塞此次基线资格的原件或源码问题。此结论不将原始媒体逐字复用当成生成改进，不代替新的 R1 全媒体冷重放。

## 原件与重放

实际 H job 1a29e311adc-d253-b064 的完整首次 launch、终态 STATUS、全 H OUTPUT、outer、manifest 与全部七份输出均按普通 Git 原件收取。七输出共 128537 字节；五份文本与两份 gzip 全部规范为完整 canonical base64，逐份核对完整 SHA256、Git blob identity 与长度。CURRENT、THETA0、BANK 的完整二进制通过固定已发表 ref 的 github_fetch_file(base64) 取得，先严格解码再完整重新编码核对，没有用摘要替代文件内容。

独立执行冻结 verifier 3c8725d29f7e7f630ef1c156728aa2d025d8e81e，使用原 math bbbcfba3a3f4e0b3f968ccdda30fc125b4e3061f、gzip 12e222b5b90ed8907c64b1f09ef0d65212f96904、R1 adapter e21913fd7b3bda0849385da1a3660c43765e6242。本次只执行纯 JavaScript 的身份、解压与精确有理数学检查。

结果为 8659 项检查、216 次有理逆函数隔离、17280 次逆函数比较、360 次局部效用计算。全部输出 JSON 的 111897 字节与 ROOT f6369df72af75df37b546231dcde1adfcc1a4321 完全逐字相等，不仅是 summary 相同。原生报告自身的 288 inverse / 23040 comparisons / 480 local evaluations 是另一组实际计数，未混入独立复核次数。

## 实际科学结论

- 1/1：eligible=true，domain failures=0，quality_passed=96
- 1/2：eligible=true，domain failures=0，quality_passed=96
- 1/4：eligible=true，domain failures=0，quality_passed=96

原 827123 个共享参数全部纳入精确球约束核对，CURRENT 与固定输入身份一致，距离在原 1/64 半径平方内。每个价位的全三物理 law、8 个 TRAIN context、56 个物理叶、224 个 payload descriptor、公共历史合并与全部 assessment 体均重新核算。实际 root 8 类、child 8 类，16 个 child 物理分支的别名均保留，不能把重复历史当成独立可观察私有创新。

beta=0 的实际 attribution 在三价格下均为 changed bytes=0、changed integer coordinates=0、numeric heads=0。每个期望模态质量等于原始输入质量门槛；96/96 通过来自合法输出锚的逐字复用。观察到的 NDU 或均值差异只能按策略、STOP 曝露、费用及递归聚合解释，不能报告数值媒体生成提升或非零残差优化成功。

完成模型方法计数 200，实际 initial=8、policy=24、pre_flow=120、post_flow=48；其中生产部分与独立控制诊断保持原登记的划分。decode=32、feedback=224。实际 caller CPU 4.263747741s / wall 4.292657254962251s、peak RSS 355311616 bytes；outer wall 5.265674143796787s。没有把不同进程各自的 RSS 峰值相加成同时占用。

## 源审与边界

完整阅读 31492 字节 verifier；其 binary64、ascii、pinBytes、p3、sphere 五个借用 helper 与既有 donor 逐字相同。核对首次 launch 身份、所有输入/后像绑定、7 项清单完备性、gzip CRC/ISIZE、全局球、公共历史、质量/费用/Q32/递归 NDU 的门顺序。未增加模型运行或新的数学定义。

本次 audit 结构检查不声称重新解码所有未保留生成媒体。原始 root 质量来自先前已独立取得的完整 BANK 与固定原始质量凭据；新的 R1 cold/media 资格、EVAL 运行、非零残差的真实接纳、encoder 训练和全局最优性仍不在此结论内。没有 H 调用、没有 native/Python/Rust 执行、没有 ref 修改，也没有新增固定全仓语义覆盖计数。
