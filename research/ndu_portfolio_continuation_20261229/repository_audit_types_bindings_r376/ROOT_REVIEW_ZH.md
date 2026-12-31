# Platform Types 跨语言审计与两处已复现修复

本批完整审阅固定85仓10件剩余绑定/conformance源，并逐件核对观察到的 main cd0a961152013bdd93da42261c04750ce4fcb0ea：十件全文相同。研究分支七个改动的旧原文也逐件核同。新增语义覆盖10件，累计1416/3898，尚余2482；不是全仓或当前main全量审计完成。

## 实际问题与修改

1. JavaScript numericProfile 从普通对象索引取得继承属性，toString、constructor、__proto__、hasOwnProperty 四个未知名称均被错误接受。生成器改为字符串与自有属性检验，并实际再生成JS；六个未知名称现在全部拒绝，三个合法profile元数据完全一致。Python与TypeScript生成文件未变。
2. Node raw conformance oracle以ASCII解码检查四字节magic，Node ASCII解码会清除各字节最高位。五个只改变magic高位的固定病例在旧oracle被接受；改为Buffer逐字节相等后拒绝。原五个合法字节向量不变，既有七拒绝例加五新例组成十二例，两语言均通过。

这是共享数值配置与序列化互操作修复。摘要算法和Rust生产解码实现没有改动；没有密码分析。数值profile错误拒绝避免把未知配置当成合法尺度/舍入定义，仍不能代替HIA/NDU算法本身的数值正确性证明。

## 实测

功能回归 H rog/1a2cb6c6bf1-13a23-3014：24命令、292身份/功能检查、143归档成员，H0/full/durable/双EOF。Python3.14.4与Node22.23.3。实际生成JS3870 B /52e677667cff54a06c8588334e0126d3831811d5ff2f7c994eaa60dc38ec3567。438是加上文件/归档回读后的总检查数，不是438个新增功能病例。

独立项目门 H desktop/1a2cb76dd7c-13a23-311f：从本地固定b336 Git对象新建独立checkout，不复制旧dirty文件，不共享target/alternates。只应用七件预定变更。正常 just test -p codex-hepta-types 实际90/90通过、0 skipped；其后正常 just fmt exit0，报告本批路径没有配置的formatter适用。没有在fmt后重跑测试。全部13检查源的最终原字与预期一致，最终dirty集合恰为七件。

本轮没有更改Rust依赖/锁文件、没有新增神经网络计算。两个完整ZIP分别以base64保存在packet，内含所有原source、前后回归日志、原RESULT及最终产物；Root完整按固定版本取回，独立验CRC、全成员与24命令双流pins。

## 范围

正例编码oracle不对任意对象承担Rust构造器的全部准入职责，TypeScript声明不替代JavaScript运行时验证。除已定位两处具体错误外，本批未提出未经复现的缺陷；曾检查的无m标志正则尾锚没有尾换行误接纳，未作无依据修改。
