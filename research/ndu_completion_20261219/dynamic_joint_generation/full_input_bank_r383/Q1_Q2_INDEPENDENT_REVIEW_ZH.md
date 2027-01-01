# 输入 bank Q1/Q2 V2 独立窄审

对象：7728bb2f4d621de627054dc91604e0da7a98c7eb，144904 B / 6457a41903a4f3901590b99403227c3e1888a43a4fe5224ca7465601c2e6dcf6。12 成员全部 byte/SHA 接合。三份保留前像逐字等于已读最终 V1 5b87a8e247b79954509a592455fda64b2e3782a1 对应成员。原 V1 及其两项发现未覆盖。

本次全文读取 V2 storage_qualification_cases.py 8890 B / 885aa700d7fa4a1f53940f72b10d3aaa848593b68a794e326dadb6c7cd27e579；全文读取 stream 的 report 后继、窄差分、修订说明和索引。stream 除 report() 外，前后完整文本分别相同；其余 stream 逻辑承接此前 V1 全文审阅。V2 context_input_bank.py 为 30949 B / cbbcbe9afaa1965f316deaa1e800e142b28f24e6392323e637d0a4c0e065ab17。

结论：Q1/Q2 在所声明受信、合作异常的源码范围内已经修正；没有发现需阻止这份后继 SOURCE_ONLY 冻结的新问题。下面不是执行成绩，V2 的 AST/import/候选/参考器/Torch/model/risk/H/provider/普通 ref 修改全部为 0。

## Q1：caller-owned 输出前缀

API 改为 run_storage_cases(journal, retained)，要求新鲜 list/dict。retained 自始由 caller 持有。fixtures 与 actual_cases 分开，不把预先构造输入冒充已返回输出。

factory 入口先发布 STARTED_OUTCOME_UNKNOWN 记录并递增 started，调用返回后置 RETURNED_CAPTURE_INCOMPLETE、递增 returned，再写实际 value.payload_le，完成后置 RETURNED_RAW_RETAINED。这些步骤都发生在后续 recovery/coverage 断言之前。因此断言失败不再使以前返回的 bank 原字只留在局部变量。

token 同样先发布 attempt；调用返回后先记实际 words，再调用 descriptor 或进入后续断言。descriptor 失败时，实际 words 已对 caller 可见，outcome 仍保持捕获未完成；pieces.append 或后续整体检查失败也不会撤销已返回原字。捕获本身发生分配错误时，不强行声称完整保全，保留 STARTED_OUTCOME_UNKNOWN/RETURNED_CAPTURE_INCOMPLETE。

异常记录保护原异常，记录错误仅 add_note；最终失败记录同样保 first_error/当前 case/work 前缀。这不证明 hard kill 或完全不能分配内存时所有内存证据均可落盘，物理 owner 的职责仍独立。

原四正常、八拒绝、factory 10 started/4 returned、token 157 started/156 returned 的菜单保持。B10 重用 B1 bank 的越界调用，actual_cases 清楚标 factory NOT_CALLED；B11 仍只检查冻结字段赋值拒绝及原 B0 word 未变。没有增加模型调用。

由固定源码逐项合计：十份 fixtures 195192 B，四份 actual bank 104704 B，156 份 token 39936 B，原字合计 339832 B；单次 hex 表示 679664 ASCII B，170 个二进制字段。此项是保存表示的静态容量算术，不是实际输出大小。owner 须只序列化一份 caller-retained tree，并另计 JSON 元数据、错误和双流预算；成功返回引用同一个 retained，不应再完整复制一遍。

## Q2：冻结历史合同与当前观察分开

report() 从初始化时 _contract_json 解析 accepted，按其原 prices 和 prepaid share 计算旧 _completed 工作。kind、parent_generation、checkpoint、完整 registry/config SHA、read_budget、tariff、invoice 均取接受时元数据，并返回 accepted_contract 和其 SHA。实际 cursor、generation、bank、状态/提交日志仍是当前事实，未被倒回旧值。

对另一份结构合法但价格不同的 tariff，_run 原合同门仍拒绝；report 的费用保持旧价，observed_current_contract 列出当前不同合同，不以观察替换记账依据。

对 tariff=None，下一 _run 的 _current_contract 调用产生 AttributeError，原异常进入 first_error、实例 poison。report 先取得 accepted 和原费用，再在独立 try 中观察当前合同；该观察失败只形成 available=false、matches_accepted=false 及有界错误字符串。它不会阻断原费用/原 first_error 的报告，也不会把 None 当成零价。此处仅按源码路径核验，没有实际构造 Torch 对象或注入异常。

失败/未终态仍不给 complete_stream_declared_fee；known subtotal 和未量化工作标志保留。共享 invoice 的单 stream 分配范围没有被改变。私有 _contract_json 本身的任意反射破坏仍不在受信 API 合同内。

## 范围与下一门

bank 字节算法和 48Tensor restore 未被此 V2 改动。纯 stdlib bank12 只能验证对应保存/边界接口，不能证明 stream 的 Torch、report、UNKNOWN commit 或实际模型路径已运行。后继物理入口/owner 必须绑定本 V2 qualifier，保留 caller-retained 原字、原异常、完整双流、前后源身份和固定资源门。

V1 正式独审 6157bb2436a90179f2f95f4d9d2e6d395086a55f 及完整包 a3e0a973727bd5bc5797cafc172d1f77e5f8daa5 继续保留。这份窄审只闭合 Q1/Q2 的源码修订，不回填任何实际 PASS。
