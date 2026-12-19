# Colab v2：只记录未消费参数数量

实际v1完整stdout892a85a121707d0ed43b1c91a510b429bf549169（950 B，SHA c92d536f140a234b790d3ecaf45d75177227b7ee492bfbf0df5275e90fb81c24）在解释器身份门后失败于len(sys.argv)==1；输出files=0/bytes=0，源码此处在source自读、目录创建与solver之前。没有观察参数值或它们产生的原因。
旧source af3cb1c3641f6241e47fd13745a6abbb304a1b64不变。新source 2c5f31352cd41f81212be0cc01a1e033bdf4736b，32139 B，SHA 32381b505aeacc36776ce318f1747bfea8d311e80bc78a17fd10e4a273bad0af。
唯一source替换：把该need改为 REPORT["unconsumed_process_argument_count"] = max(0, len(sys.argv) - 1)。只记录数量，不读取、输出或消费argv中的值，不把参数送入数学core。
core、8解析案例/12拒绝/尾例、全部数学验证、24个相对产物路径、60/45秒、55/56CPU、256MiB AS/2MiB输出、失败保存逻辑均原字不变。
新source路径和request-id为ndu-continuous-signed-inner-colab-20261218-v2；这是已终止并已收回旧失败后的新源码版本，不是unknown状态下换key。execute原文e3d43e119d615adb010ab72e7ffaf6c0d030db76、collect/release原文997b16c2309d78fe2480c939250f70e92b9baeb1均保留。
产物仍用原continuous_signed_originals_v1名称及schema，这是输出布局；由新normal job/intent/source身份区分运行。create-only目录门仍在，不覆盖已有原件。
CREATE仍四支持字段absent；PLAN/EXEC/INSPECT/COLLECT只变request-id/source路径/idempotency key，原资源及24 artifact列表不变。
本包只做文本/JSON/hash/可逆替换，未AST/import/solver/oracle/RNG/H/ref。新实际job及数值结果仍待ROOT正常执行；v1未调用的算例不计通过。
