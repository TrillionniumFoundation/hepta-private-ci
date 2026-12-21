# Cold 启动器身份声明补正

T 在 334808eca0628b6b82c4037f4bb07d80a5eff1f6 的增量审阅中发现：COLD_PROCESS_TEMPLATE 973639af3e66f039db84baffbf34aac50e311bc0 的 request_template.args[3] 已含新 INPUT 模板 SHA40fc8928…，但 bootstrap 对象仍声明旧 e67dab / e44a4032…，且作者 DEL 错标启动器不变。该遗漏属于模板正文与来源声明不一致，尚无新 cold 实际运行。

现把原 inline 正文原字封为 cold_bootstrap.py 44954e21bd27b94f644a7d74e8c5e4ff01eb80bb，3892 B，SHAea1735769abd593fc10581973f039004742c5baa1dc9bf04f65c96e0b3a816bd，并仅修正 COLD_PROCESS_TEMPLATE 的 bootstrap Git/SHA 字段。request_template、cold INPUT、cold source、预算、菜单、十一处实际绑定位置全部不变；生产者 source/INPUT/PROCESS/stage 均不受此补正影响。

本附录优先于 334808 中的 cold.bootstrap_unchanged 声明和该包 cold process 针。旧错误模板与旧启动器全文继续保留。作者之前 140 项元数据检查遗漏了 cold inline-to-declaration 比较，不能用该检查数替代这个缺口；新后像已显式核完整 inline 文本等于封存启动器，除 bootstrap 字段外 parsed PROCESS 全结构相等。

本文无实际验收、运行或 thetaF 结论，作者 0 H / model / solver / AST / compile / ref。ROOT 独占实际绑定及调度。
