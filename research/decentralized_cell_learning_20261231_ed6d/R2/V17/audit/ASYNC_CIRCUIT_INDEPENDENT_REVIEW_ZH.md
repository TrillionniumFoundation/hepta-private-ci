{
  "schema": "hepta.async-circuit.peer-static.revision002.v1",
  "reviewer": "/root/chain_audit",
  "prior_peer": "2f847c4d80bd60e335935e915fcb83803d2317b1",
  "old_blob": "13462e120ba9bf45ce531686fcb84c285adbfdcb",
  "new_blob": "2d4bbfe3696abd5832e0a897a86296a8e799a0b4",
  "bytes": 9773,
  "sha256": "7bb91b52b2f3ba3f518445ada8b876960433cfa9d9ac7f5329c30fb22166caf1",
  "exact_changed_span": {
    "old": "若组件的数值实现误差最多 εᵢ，而 j→i ",
    "new": "先要求实际送入 F 的解码、适配后消息仍属于相应 Xⱼ；δᵢⱼ 衡量的是这一步完成后的误差。可以在输入侧使用固定 Xⱼ 的非扩张投影，此时相对于原来就在 Xⱼ 内的消息，投影不会放大误差。若未保证此域条件，则须另证 C 对包含实际输入的扩大域仍成立。只在输出侧裁剪不足以补救：例如 X=[0,1] 上恒为零的 F 有 C=0，但域外的实现可能输出任意值，不能用 Cδ=0 限制它。\n\n在这个输入域前提下，若组件的数值实现误差最多 εᵢ，而 j→i 的实际准入"
  },
  "conclusion": "已核唯一文字跨度正是式(7)前的输入域/实际解码后误差条件。非扩张输入投影相对X内真实消息不增误差；域外须另证扩大域C；输出裁剪不足的反例准确。其余全部字符与原件一致，B+D等公式未改。上轮域条件缺口已在理论文本闭合；未增加生产验证或数值资格。",
  "scientific_calls": 0,
  "AST": 0,
  "native_calls": 0
}
