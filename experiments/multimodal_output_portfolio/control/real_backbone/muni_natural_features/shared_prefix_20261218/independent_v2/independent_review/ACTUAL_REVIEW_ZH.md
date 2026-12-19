# Shared-prefix v2：实际原件独立验收结论

ROOT 对冻结 reader 的唯一实际运行 exit 0、passed=true、failures=[]。本页基于实际 invocation 与完整解析的 verification，未重跑 reader 或科学计算。
闭合的是固定 25-step 网格、同进程新 cursor 对象续接的有限原件一致性门；不扩大为自然控制收益、模型质量或跨进程恢复。

## 实际证据身份

reader 为 a1d165a2b408d009912c35a6fc024b3e034c5030，328 行/22,272 B，SHA256 ddb158e6e1f8e06120d2687b84d498d747a1626f804a2bee101019ad1101c3d6。
结果 ZIP 为 1,243,496 B，SHA256 59cbbde5704301c34c62e7b6b447912e20e20cf9cdb57c8d8e941e68f4f591d8。
verification.json 已完整解析：284,567 B/9,708 行，SHA256 af851f1a860872f65b1b504627307a8f825c8fbe92659f7ac8134c0be0b1715d。
ACTUAL_INVOCATION.json 已全文读：实际 primary-runtime Python 使用 -I -B，argv 指向冻结源/ZIP/旧11件，outer timeout=40，exit=0，source_before_after_identical=true。
invocation 记录 stdout SHA256 07887933a4654a096c7e6ad52b11843437486eb5e5509dc221020bc1ef9a3b95、stderr 为标准空摘要 e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855。
审阅中曾因共享 exec 离线未能补读原件；正常恢复后 ROOT 已完整读取 verification、invocation、stdout 和 stderr，逐件核对长度/SHA256，并将全部原始字节保存为 Git blob。verification 原 blob 为 9fa74d6fcc94d895824b628a470e7b9a34ed505f；invocation 为 6fceef8d904e19c255a024d99c60e6a9455e8847；stdout 为 ce7ed1919119b5a929faea75229156b1ebbf1f4e；stderr 为 Git 标准空 blob。原始失败读取没有被改写为成功，本次回收是独立的新读取。

## 实际通过范围

| 对象 | 实际记录 |
| --- | --- |
| 固定历史来源 | 11 件，5,469,231 B，提交25849acf5fbcedc22b686a3360755608ec12e16d；size/SHA256/Git SHA1 全匹配 |
| 新结果 | 外 ZIP 49 成员全 CRC；其中42结果共1,693,284 B，与manifest逐件size/SHA一致 |
| NPZ/NPY | 4旧+38新NPZ，865个NPY成员，CRC/header/dtype/shape/payload长度均通过 |
| 终点 | 12端点对历史25-step原数组float32 bytes全相同，每个maxabs=0 |
| 调用轨迹 | 全600条，对历史对应slice的六个冻结字段逐条相同，每case50条 |
| 持久状态 | 全36checkpoint身份/metadata/state/时钟/预算/terminal通过；1/7状态接后续trace，25接终点 |
| 计量 | 600 batch calls、4800 sample calls、329357721600 decoder linear MAC；layer/context算术及报告一致 |
| 拒绝/负例 | 18条原拒绝回执一致；负checkpoint首个float32改动与旧state hash失配通过 |
| 输入保持 | 13个本地输入（ZIP、旧11件、来源表）末尾再核SHA；reader自身另有ROOT前后相同记录 |

75个decoder tensor hash记录与before/after、定义/source/package/precision绑定一致；reader没有重载模型或重读权重tensor。
grid_pos/null-label的未保存tensor仅核digest跨metadata一致；普通label0与grid时刻bytes由reader独立重建。
18条拒绝是producer已保存的实际回执；reader校验回执、负例和调用总数，没有再执行cursor拒绝路径。

## 资源窗口与未闭合范围

producer发布前CPU=68.940126953秒、wall=87.01666697859764秒、peakRSS=647786496B；包含其imports/load/verification/checkpointI/O，不是单独decoder核耗时。
reader发布前CPU=0.6195904250000001秒、wall=0.6299397930006307秒、peakRSS=40882176B；ROOT外层调用wall=0.8729453429996283秒。不同窗口不相加为一个科学运行成本。
reader model_calls=0、science_or_model_modules_imported=false；没有新增训练、模型、采样或旧科学重跑。
1/7 checkpoint是固定25网格的中间态，不是历史独立1/7-step终端输出；没有prefix质量、early-stop policy、崩溃或跨进程恢复实验。
新v2成功不改写SOURCE_BINDING中原独立job historical outcome=unknown。旧未知任务保持其历史状态。
此机制门支持后续共享生成前缀接线；真实自然闭环收益、总体joint-law误差、canonical NDU、owner/learner接线和全四模态训练仍需各自验收。

ROOT 发布补记：上述回收段由实际字节核验补全；其余独立审阅正文保持原 blob f8742e6cec8cdeda41b6a036b83529ae7f53bf8f。没有重新运行 reader 或科学程序。
