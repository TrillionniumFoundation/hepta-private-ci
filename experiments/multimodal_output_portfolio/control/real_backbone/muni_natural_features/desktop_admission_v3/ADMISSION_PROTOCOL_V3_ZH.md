# Natural36 V3：准备语义检查与单一 120 秒准入

## 已取得的真实准备原件

依赖 V3：110a2c8d5b7336fb2930ce6204e71fada9b3f927，14,250 B，SHA256 4c942252eadd1c99f4657853721c17404edc1abb67f1d8a4d403d7bca29726c3。五项真实导入为95955c237e68747515843c7e21a43bd20e0f61be。原42-source stage为285ae36f481076fe582205b142960bbc7ccd4cab，11,023 B，SHA256 7da83ddce9377660c8a89bb84f6e2de123e3bc02f397018672148afed3944244，绑定42文件/597,103 B。

原资产job1a2865fce6c-774e-379d现由root确认实际exit0。完整receipt51c9300cd19eb092f1cfc7501b0452948d0272de，10,298 B，SHA256 81452aab6cbb52588dc4ff859e05fd0d02be550e6a710f50135a388a88ad4fda。实际全文读取并逐项比对了固定12资产的URL/SHA/size：total2,251,181,069 B，其中8图2,555,427 B，全部complete；0retry/0resume/0forward。此记录不是新科学或本wrapper已执行的证据。

当前config_v3_pending.json仍configuration_ready=false：root须补三项真实H终态原文的外锚以及现有route-evidence身份，再审阅冻结最终config。不得把待填模板直接当作可运行配置。

## 不变来源与新增入口

原已stage的42份源码、其中19份科学输入、36个posterior/context/seed/steps组合、8张照片、指标、费用、阈值、source300秒/outer360秒均保持字节与协议不变。

新增preparation_guard_v3.py（3971cd84b5442c3b8d288647013337b906285a77，16,249 B）与admit_quality_prepared_v3.py（4e945e0831c0c151cd756445dbfbf9c870f3c28a，14,927 B）。复用原preparation_runtime.py67b78e9bdd7324b669fcddb787302b5ef1af2e93和portable manifest d310f9f97328a2966270d38cffe7ffbf065721a9的同字节副本，不修改部署中的原文件。各SHA/原件路径见本次source manifest。

子进程按同次raw bytes核SHA后compile原quality_contract3483、quality_precision a922及admit_quality d65f；C/P以原模块名注册，仅调用一次原admission.main。没有PYTHONPATH注入、vendor shim、旧Python源码搜索或修改原science文件。

## 前置语义与来源检查

guard为纯标准库，不import模型。它拒绝重复JSON key、非有限数、symlink、非当前用户文件、多个硬链接、非canonical路径、读取前后稳定签名变化、缺失或不符bytes/SHA/Git锚。读取可更新atime；稳定签名只核dev/ino/size/mtime/ctime。

- Stage：核完整schema、complete/errors、唯一42文件及三身份、原e88c科学闭包、zero imports/forward；再重哈希当前全部42份小源。
- Dependency：核V3完整receipt及source36ea/common67b/import verifier5d7；install/pip_check/five_imports/pip_freeze四项实际start、exit0、group absent、cleanup成立；完整plan与实际imports相互绑定。
- Lock：核原289f CPU lock、实际14项wheel name/version/SHA及wheelhouse。Torch2.14.1+cpu、torchvision0.29.2+cpu、NumPy2.4.6、Pillow13.0.0、einops0.8.2等版本只取实际V3 frozen plan。torchvision兼容性沿真实METADATA记录，不猜版本。
- Imports：核五个真实包、全部14分发版本、task venv路径、intra/inter-op1、errors空、zero model/science。新child中原admission仍真实import这些包；随后再次读取当前14分发版本及模块路径。未声称独立重哈希全部安装包代码。
- Assets：核f8f/common67b/d310对应的完整原receipt、12项固定URL/SHA/bytes及每项complete、原单图8MiB/总图32MiB/总资产2,282,180,074 B上限。guard先核当前普通文件stat；完整大文件独立重哈希由受监督的原admission执行，并逐项与传输receipt交叉核。partial的流式前缀hash不作为成功准入。
- Route：核冻结的route evidence字节及cpu_reference、quality_output_observed=false、normal_cloud_exact_asset_admitted=false，且科学输出仍空。

三份source_stage.terminal.json、dependency_install.terminal.json、assets.terminal.json是root已从正常H接口取得的原始文本。guard核其raw bytes/SHA，并要求最终config明确root已判实际exit0。它不重新查询H，也不从任意JSON文本推导服务状态；此终态语义信任边界显式写入最终报告。准备receipt本身的complete/schema/哈希则由guard实际检查。

## 单一时间和资源合同

parent从进程早期START起算原120秒，涵盖读源、snapshot、guard、child、最后原件写入与stdout。child最晚截止START+114，预留共享2秒kill/reap和4秒发布；传给child的是实际剩余duration。child用自己的局部起点辅助检查，父截止有权威。旧admission内部120秒不会重置这次有效窗口：即使import/文件读阻塞，parent也在更早截止发killpg并reap。

冻结common67b.command仅启动一个独立进程组；leader退出后仍核group，不留后代；cleanup超过共享2秒也失败。child在模型import之前设置Linux parent-death SIGKILL并核父PID。失败不自动重试。

普通H继续原120秒、MemoryMax4GiB、CPU100/nice15。parent与child实读memory.max4294967296、cpu.max quota=period，实际affinity一核/nice15；不擅加AS限制，不把RSS当硬cap。child继承白名单单线程环境，Torch intra/inter-op设为1。没有pip、网络、provider或模型forward调用。

## 原件与最终报告

在原task root下新建admission_inputs_v3和admission_prepared_v3；后者必须不存在。42原文件不重stage、不覆盖。

保留source_snapshot、preparation_checks.json、child.stdout/stderr、child_runtime.json、完整original_admission.json。最终admission_prepared_v3/admission.json保留原muni-natural-feature-admission-v1 schema供未改run_quality使用，但admission_wrapper明确真正的V3 producer/旧d65f调用/资源与来源。原raw complete不能绕过父失败。

最终source_files增加原42源、准备/路由/终态证据、wrapper/guard/common/manifest/config以及实际child/check/old-admission原件的descriptors。原run_quality会在forward前重新核这些字节，原科学计算保持不变。

本次新输出≤8MiB，final report≤512KiB并预留该空间；stdout/stderr各≤2MiB。已有权重、venv与先前任务不误计为本次新输出。观察包络不是磁盘quota。完整stdout后再测总字节/时间，越限只失败重写final admission并exit4；必须同时核最终complete和真实exit0，不能信先前打印的可能过时SHA。H外层若硬截止终止本进程，缺失/部分final即不准入，不能补造成功。

## 待root冻结的一次实际入口

新输入目录：
/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/admission_inputs_v3/

Create-only放入wrapper、guard、common、portable_manifest.json、最终config.json及三份terminal.json。待填模板65ee2b59bf0c4892cc1c3cfca445abfb21492009不是最终可运行配置。

argv依次为：
/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/bin/python
-I -B
/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/admission_inputs_v3/admit_quality_prepared_v3.py
--config /home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/admission_inputs_v3/config.json
--config-sha256 FINAL_ROOT_REVIEWED_CONFIG_SHA256
--wrapper-sha256 7e578d1498be643cb709a83297b86f0c53bccec22135eed9eb413bb6ef4882ec

本候选只文本/JSON/hash检查，未AST/import/执行。完成独审及真实配置冻结后由root唯一准入；科学forward仍需另外按原36-plan协议执行，不能把此准备门叫作科学结果。
