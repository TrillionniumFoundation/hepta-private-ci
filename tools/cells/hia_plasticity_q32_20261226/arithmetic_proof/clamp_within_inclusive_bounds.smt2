; benchmark generated from python API
(set-info :status unknown)
(declare-fun hi () Int)
(declare-fun lo () Int)
(declare-fun delta () Int)
(assert
 (<= lo hi))
(assert
 (let ((?x36 (ite (< delta lo) lo (ite (> delta hi) hi delta))))
(let (($x84 (and (<= lo ?x36) (<= ?x36 hi))))
(not $x84))))
(check-sat)
