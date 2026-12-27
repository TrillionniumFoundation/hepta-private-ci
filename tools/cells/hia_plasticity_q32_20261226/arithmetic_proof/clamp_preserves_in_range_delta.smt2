; benchmark generated from python API
(set-info :status unknown)
(declare-fun delta () Int)
(declare-fun lo () Int)
(declare-fun hi () Int)
(assert
 (<= lo delta))
(assert
 (<= delta hi))
(assert
 (let ((?x36 (ite (< delta lo) lo (ite (> delta hi) hi delta))))
(let (($x123 (= ?x36 delta)))
(not $x123))))
(check-sat)
