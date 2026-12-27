; benchmark generated from python API
(set-info :status unknown)
(declare-fun p00 () Int)
(declare-fun p01 () Int)
(declare-fun p10 () Int)
(declare-fun p11 () Int)
(assert
 (>= p00 0))
(assert
 (<= p00 18446744065119617025))
(assert
 (>= p01 0))
(assert
 (<= p01 9223372034707292160))
(assert
 (>= p10 0))
(assert
 (<= p10 9223372034707292160))
(assert
 (>= p11 0))
(assert
 (<= p11 4611686018427387904))
(assert
 (let ((?x56 (div p00 4294967296)))
(let ((?x40 (mod p10 4294967296)))
(let ((?x51 (mod p01 4294967296)))
(let ((?x54 (+ ?x51 ?x40)))
(let ((?x49 (+ ?x54 ?x56)))
(let ((?x46 (mod ?x49 4294967296)))
(let ((?x17 (div p10 4294967296)))
(let ((?x52 (div p01 4294967296)))
(let ((?x57 (+ p11 ?x52)))
(let ((?x15 (+ ?x57 ?x17)))
(let ((?x66 (+ ?x15 (div ?x49 4294967296))))
(let (($x47 (and (and (>= ?x54 0) (< ?x54 18446744073709551616)) (and (>= ?x49 0) (< ?x49 18446744073709551616)) (and (>= ?x57 0) (< ?x57 18446744073709551616)) (and (>= ?x15 0) (< ?x15 18446744073709551616)) (and (>= ?x66 0) (< ?x66 18446744073709551616)) (>= ?x46 0) (< ?x46 4294967296))))
(not $x47))))))))))))))
(check-sat)
