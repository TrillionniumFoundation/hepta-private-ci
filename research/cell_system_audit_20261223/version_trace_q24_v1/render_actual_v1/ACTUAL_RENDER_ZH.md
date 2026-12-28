# HIA 版本迹真实生成原件

一次原 h job `1a2a639ca1f-d253-17fb2` exit0，实际生成 trace.hepta 103,837B、prepared.hepta 103,829B 与 program.json 863,685B。17科学源码和254个编译器引用在生成前后同字节。原观测167,232,307ns；生成阶段编译器f0=[0,0]、应用f0=0，因此此结果仅表明固定源码生成完成。

RENDER_ARTIFACT_V1.tar.gz 包含全部五个原生成文件；CANDIDATE_SOURCE_V1.tar.gz 保留完整24成员候选包。两个包与实际固定输入同字节。trace.hepta 单独提供以便审阅，编译/链接结果在后续独立阶段记录。

状态逻辑是八个参数版本的迹，不是八个功能细胞。零workspace是调用接口参数，不是零栈或零RSS。真实对象和最大调用路径栈未核验前，不进入固定应用资格。
