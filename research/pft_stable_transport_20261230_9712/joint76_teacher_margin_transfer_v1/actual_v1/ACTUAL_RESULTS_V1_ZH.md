# Teacher margin/EOS 条件迁移：唯一实际结果

固定source tree 60f9bdca2b96f14e9c00ee76bf5b8ad8e361e0c2通过独立静态审阅后，Root唯一compile/factory/check正常返回。完整结果及回执已Git逐字读回。

结果conditional_four_sequence_transfer_sufficient：12/12严格正margin下界，四条三token链在共同父锚、hidden、FP32、outside、解码状态及正常完成条件下保留最后EOS。原margin≥1充分门0/12；基本h128保护仍0/192。实际模型/teacher/自由生成及外部条件验证字段全部false。

146主要动作全部完成。36个F64 hex、48个旧dyadic、36个bound整数转换；4次SHA共660371逻辑字节。无新F32/dot/RNE/solver/model/NPZ，不重算旧margin。Date.now668ms、工具约0.7s，CPU/RSSnull。

RESULTS.private.json为30215 B，SHA256 3bb630e87d619f5c6f487aba3670fc168f56185383128472e5b5e77065119b7c；INVOCATION_RECEIPT.json为1166 B，SHA256 e207056f305942d48ed1019374c7fa9a7b226fdbea577975d0782ebd503b863e。12个prefix的D/q/b/c/m/L、两道门与四条chain全部保留。独立peer145项留存检查不重算科学。

本结果是固定有限条件推论，后续native88与未见任务检验仍需真实执行。
