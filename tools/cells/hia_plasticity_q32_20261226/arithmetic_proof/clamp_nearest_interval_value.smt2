; benchmark generated from python API
(set-info :status unknown)
(declare-fun hi () Int)
(declare-fun lo () Int)
(declare-fun other () Int)
(declare-fun delta () Int)
(assert
 (<= lo hi))
(assert
 (<= lo other))
(assert
 (<= other hi))
(assert
 (let ((?x114 (- delta other)))
(let ((?x36 (ite (< delta lo) lo (ite (> delta hi) hi delta))))
(let ((?x130 (- delta ?x36)))
(let (($x121 (<= (ite (>= ?x130 0) ?x130 (- ?x130)) (ite (>= ?x114 0) ?x114 (- ?x114)))))
(not $x121))))))
(check-sat)
