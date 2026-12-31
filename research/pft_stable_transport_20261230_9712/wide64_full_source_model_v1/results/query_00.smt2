; benchmark generated from python API
(set-info :status unknown)
(declare-fun initial_caller_bytes () (Array (_ BitVec 64) (_ BitVec 8)))
(assert
 (let ((?x63 (ite true initial_caller_bytes initial_caller_bytes)))
(let (($x11 (or false)))
(or (not (or true false)) $x11 (and (distinct ?x63 initial_caller_bytes) true)))))
(check-sat)
