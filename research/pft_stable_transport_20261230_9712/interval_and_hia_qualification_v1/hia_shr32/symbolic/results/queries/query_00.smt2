; benchmark generated from python API
(set-info :status unknown)
(declare-fun input_x () (_ BitVec 64))
(assert
 (let ((?x29 (concat (_ bv0 32) ((_ extract 63 32) input_x))))
(let ((?x35 (bvashr input_x (_ bv32 64))))
(and (distinct ?x35 ?x29) true))))
(check-sat)
