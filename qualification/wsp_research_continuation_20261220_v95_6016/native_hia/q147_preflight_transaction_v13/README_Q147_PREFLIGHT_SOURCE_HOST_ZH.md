# V13：原生范数事务接合源码与实际 12 项 host 资格

本记录只冻结源码和已完成的 host 资格。实际唯一资格 exit 0：12/12，错误与失败均为零，CPU 1.775686714 秒、wall 2.056881226999394 秒。全部来源及输入保持原字，HIA、VM/native 进程、Actor、PMF、模型调用均为零。后继正常 live 结果必须另附，不能从本结果推断已经运行。

四件新模块固定每端点 109 秒 CPU、160 秒 wall 的统一事务预留，把实际捕获的原生整数预检放在首个参数写入之前，并保持同一 owner 的完整 inverse。预检的三次调用上限包括一次范数核和两次参数页。正常代码 admission 另计，历史研发总费用不宣称已完整覆盖。

12 个用例分别覆盖新合同、完整证书及边界、已知拒绝、畸形/冲突证书、完整 capture/input 绑定、错误 lease/input、效果前统一预留、范数拒绝阻止参数与质量、unknown 不重放、质量拒绝同 owner inverse、不可跳过预检、完成后不可重置预算。测试 backend/producer/lease 是显式 fixture，14 次 fixture 调用包含 8 次 Python oracle 和 6 次参数参考；这不是实际 native 证据。

history/SOURCE_FREEZE_README_ZH.md 保留当时“尚未执行”的来源文档原字，未倒填历史。原 manifest 的执行字段也仍表示源冻结时的状态；实际执行证据是 host/RESULT.json 与完整 stdout。本公开包不含私有权重、host 配置、RPC、stage 内嵌载荷。公开来源可读，重现相同用例仍需原已固定的私有输入。

精确算术核和参数页属于 HIA/native；中心与源码绑定、成本 owner 和 fresh Actor/PMF 仍是 Python。此包不宣称整套 NDU/HIA 原生化、生产采用或新的泛化结果。
