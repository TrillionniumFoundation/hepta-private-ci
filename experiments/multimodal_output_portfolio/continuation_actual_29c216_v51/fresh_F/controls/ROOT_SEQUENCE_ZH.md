# Root 顺序：一次 fresh F，再新 N1

author侧只有源/AST/元数据检查，0函数资格、0H、0科学。旧08d F与df047 N1不变。

| 角色 | MF SHA256 | 新安装目标 |
|---|---|---|
| fresh F | `544fbf26137484340e58b8fb0bebd924fb29e141feb4e231a7e039891037a45f` | `/home/qian-qi/HeptaRuntimeTasks/ndu-live-encoder-forward-29c21622-v1/source` |
| 新N1 consumer | `7c11a909c2ad0b1353c8c4fa345f960eccbec2c76cd751ea3ffcfb23178a2cbc` | `/home/qian-qi/HeptaRuntimeTasks/ndu-lazy-live-encoder-n1-29c21622-v1/source_package` |

两份NORMAL_INSTALL_REQUEST各自create-only，不复制模型或环境。fresh F为62 ZIP成员/26AST，N1为49成员/32AST。installer仍120work+30close、150absolute、180normal、CPU90/120、AS256MiB。formal字段是stdin。

## 一行实际顺序

以02为例；03是另一原输入的替代入口，不默认要求两行同时执行。

1. root源审后执行fresh F的安装请求；新N1可先安装，不能在新F实际完成前启动。
2. 执行NORMAL_MAKE_FORWARD_02.json。仅生成新F授权intent，引用真实V4 preparation和原raw pins；输出位于fresh F根的 `metadata_forward_02_v1/CONTROL.NORMAL_REQUEST.json`。metadata不执行模型，也不声称当前prep/F通过。
3. root完整读取并执行该CONTROL请求。原CONTROL生成 `unit_02/forward.BINDING.json` 与 `unit_02/forward.NORMAL_REQUEST.json`。root读取后者再启动一次F。新F key为`ndu-live-encoder-forward-29c21622-v1-02-forward-first`，保持1440s/16GiB/1CPU。
4. 等真实终态，保存完整request/start/status/logs。以下小原件均在fresh F根：`unit_02/forward_once_v1.RECEIPT.json`，`unit_02/forward_once_v1/{RESULT,VALUE_TICKET,FORWARD_REPORT,FULL_TYPED_READBACK}.json`；全档是`unit_02/forward_once_v1.original.zip`。实际大小须读取，不能预填旧69成员或旧SHA。档门仍96MiB/256成员。
5. 将ADMIT_FORWARD_02.template.json的全部描述符和job填为真实原件，再调用SOURCE/CONTROL.py：

   `--action admit --source-sha256 544fbf26137484340e58b8fb0bebd924fb29e141feb4e231a7e039891037a45f --input <实际ADMIT原JSON> --input-sha256 <原SHA> --output REMOTE/control_admit02_first`

   normal用desktop `/usr/bin/python3 -I -B -u`，cwd fresh F REMOTE，timeout120、memory1GiB、CPU100、nice15；独立key`ndu-live-encoder-forward-29c21622-v1-admit-02-first`。这是saved-only原完整admission，不重算F。
6. 新N1的N1_ACTUAL_02.template.json中，forward直接复制真实ADMIT输入的actual对象；完整保留四normal、receipt、archive、unit_binding和job。另填current_environment、checkpoint、58b6完整source root、2b7a完整source root和entropy。

   完整sampler根由原root_sampler_execution_v1/ACTUAL_NORMAL_REQUEST.json和安装结果确认：`/home/qian-qi/HeptaRuntimeTasks/ndu-input-only-categorical-29c21622-v1/source_package`，MF5996B/2b7a2ca5。GC R2裁切的dependencies/sampler不是完整替代。58b6 locator仍须由完整MF实际核实，N1自身逐件全读。

7. 新N1 source内BUILD_BINDING.py原字生成实际normal，参数是：

   `--source-root <新N1 source_package> --source-sha 7c11a909c2ad0b1353c8c4fa345f960eccbec2c76cd751ea3ffcfb23178a2cbc --actual-inputs <根填实JSON> --python /home/qian-qi/HeptaRuntimeTasks/ndu-desktop-projection-29c21622-v4/shared_environment_v1/venv/bin/python --metadata-output <新metadata目录> --run-output <新actual目录>`

   root明确设execution_authorized=true，使用新key `ndu-lazy-live-encoder-n1-29c21622-v1-02-first`。helper仍只metadata；新N1 normal保持1140s、内部900+180、CPU840/900、AS3GiB、1CPU。源/目录/key全新，不启动旧df047。
8. root执行新N1并保留完整typed原档。前驱F实际4次foundation，N1自身0次；两者真实成本合并展示，环境扫描/IO也在端到端wall中。

## 精确范围

原58b6源码相等门总数是 **19=7算法+9helper+1个NDU pins+2个desktop ep_environment/ep_entry**。UNCHANGED_58B6_SOURCE_GATE.json逐件保存原pin；不是19再加2。源内历史文稿提及19及entry/env应按此集合读取。

N1始终执行common4；Stop/paid为18/40 core Recorder，packet5、checkpoint63、codec13；paid另有一次ActiveStep的3个event；条件candidate仅0或1个。固定words不作为自然随机性证据。文本抽样位置是mask可知的待补槽，原compose保持observed字符。

OWNER_AND_RECURSION_GAPS_ZH.md列明current-state、clock、RNG journal、Agentd opaque token和commit缺口。本包不写全局first-run/单消费断言，不要求全host库存，不填假owner/quality PASS。
