; benchmark generated from python API
(set-info :status unknown)
(declare-fun guard_high () Int)
(declare-fun guard_low () Int)
(assert
 (>= guard_high 0))
(assert
 (>= guard_low 0))
(assert
 (< guard_low 4294967296))
(assert
 (let ((?x115 (+ (* guard_high 4294967296) guard_low)))
(let (($x51 (<= ?x115 9223372036854775807)))
(let (($x18 (<= guard_high 2147483647)))
(let (($x40 (and $x18 $x51)))
(let (($x54 (= $x40 $x51)))
(not $x54)))))))
(check-sat)
