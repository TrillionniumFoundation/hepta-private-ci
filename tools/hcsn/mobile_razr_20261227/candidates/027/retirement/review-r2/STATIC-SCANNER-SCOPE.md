# 旧模型退役：静态资料的证明范围

这批追加材料没有删除文件、改写生产代码或执行手机任务。`RETIREMENT-EVIDENCE-PLAN-r2.json` 仍是待证计划；`complete` 和 `retirement_qualified` 保持 false。

`inspect_retirement026.py` 只接受其固定 SHA 对应的原 026 BUILD-RESULT、JAR 和 APK。它读取完整 ZIP，记录文件身份、Java 常量池/成员/描述符引用及选定文字匹配。`inventory_complete` 的含义是这组固定输入的元数据收集完成，不是最终 027 的完整依赖或可达性证明。

执行入口为 `python3 -I -B inspect_retirement026.py --parent-result <固定026结果文件> --out <全新且与输入隔离的目录>`。它拒绝不同版本的 JAR/APK；不要改 pin 让当前 027 文件冒充 026。实际026采集尚未观察到，本批附带的是原先实际执行的五项 HOST fixture 检查、其源码和原输出，没有重跑或提升为真机通过。冻结的 qualifier 使用原执行目录布局中的 `root-inputs/support/build_candidate016-r2.py`；该原 reader 的 SHA 在 qualifier 中固定，未在本批重复携带。

计划 stage 1 的 “class/native/string-reference collector” 只表示 Java 元数据与 APK 中 native 文件的身份记录。scanner 没有 ELF DT_NEEDED、SONAME、JNI 注册或 native 调用解析器。它对明确的 `lib*.so` 字符串建立映射，不能据此穷尽裸 `System.loadLibrary` 名称、动态拼接、反射、DEX 或 native `dlopen` 引用。

当前原件足以核对三个待退役 JNI 的名称、大小和 SHA。已取得并独立审核的**新** HTP JNI，其直接 DT_NEEDED 只有 `libdl.so`、`libm.so` 和 `libc.so`，因此不直接链接这三个旧库。这不说明旧库自身、其他 retained 库、动态调用或历史清理没有依赖。

三个旧 JNI 的实际 ELF 尚未取得；完整 current/final JAR 与 DEX 引用、App 私有旧权重盘点、历史 import/process/Binder 的不存在或原 owner 清理闭环，也尚未由这批资料证明。Provider、LiteRT service 的新工作入口虽在提供的原 Java 源中硬拒绝，status/cancel/cleanup 和 HCSN 共用的 lease/cancellation 仍须保留到其独立条件满足。

`RUN-APK-R4-AFTER-JAVA-R6.sh` 只在实际 r6 class gate 成功且绑定一致后调用固定 r4 packager。其独立源审只证明 CLI/字段接线，不产生 class gate、APK、签名、安装或业务成功。
