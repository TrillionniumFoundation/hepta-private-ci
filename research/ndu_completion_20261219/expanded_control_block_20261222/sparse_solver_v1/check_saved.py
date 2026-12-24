"""Verify saved exact equations; does not import the constructor or run elimination/LP."""
from rational_budget import Book, inputs, stopped


def vector(raw, size, book):
    book.need(type(raw) is list and len(raw) == size, "saved_vector_shape")
    return [book.read(x) for x in raw]


def matrix(raw, rows, cols, book):
    book.need(type(raw) is list and len(raw) == rows, "saved_matrix_shape")
    return [vector(row, cols, book) for row in raw]


def indices(raw, limit, book):
    book.need(type(raw) is list and len(raw) <= 3
              and all(type(i) is int and 0 <= i < limit for i in raw), "basis_indices")
    book.need(raw == sorted(set(raw)), "ascending_unique_basis_indices")
    return raw


def check(document, saved):
    book = Book("check_saved_sparse_equalities")
    partial = dict(checked_columns=0, checked_rows=0)
    try:
        B, b, zero, one = inputs(document, book)
        book.need(type(saved) is dict and saved.get("schema") == "hepta.sparse-nullspace.result.v1"
            and saved.get("complete") is True and saved.get("failure") is None
            and saved.get("status") in ("positive", "inconclusive"), "complete_saved_constructor")
        cert = saved["certificate"]
        fields = {"rank", "I", "J", "basis_rule", "inverse", "row_coordinates", "row_span_lambda",
            "columns", "selection_rule", "selected_j", "z", "verification", "Gamma_determined",
            "real_model_or_endpoint_evaluated"}
        book.need(type(cert) is dict and set(cert) == fields, "exact_certificate_fields")
        I, J = indices(cert["I"], 32, book), indices(cert["J"], 3, book)
        r = len(I)
        book.need(type(cert["rank"]) is int and cert["rank"] == r == len(J),
                  "certificate_rank_dimensions")
        book.need(cert["basis_rule"] == "ascending_independent_columns_then_ascending_independent_rows"
            and cert["selection_rule"] == "largest_gamma_then_smallest_j"
            and cert["Gamma_determined"] is False
            and cert["real_model_or_endpoint_evaluated"] is False, "certificate_scope")
        inv = matrix(cert["inverse"], r, r, book)
        row_c = matrix(cert["row_coordinates"], 3, r, book)
        lam = vector(cert["row_span_lambda"], 3, book)
        A = [[B[i][j] for j in I] for i in J]
        for i in range(r):
            for j in range(r):
                value = book.dot(A[i], [inv[k][j] for k in range(r)], zero)
                book.need(book.equal(value, one if i == j else zero), "saved_inverse_identity")
        for i in range(3):
            for k in range(r):
                value = book.dot(row_c[i], [A[t][k] for t in range(r)], zero)
                book.need(book.equal(value, B[i][I[k]]), "full_row_basis_equation")
            for k, chosen in enumerate(J):
                if chosen > i:
                    book.need(book.equal(row_c[i][k], zero), "lexicographic_row_basis_certificate")
            if i not in J:
                book.need(book.equal(lam[i], zero), "lambda_supported_on_J")
            partial["checked_rows"] += 1
        for j in I:
            book.need(book.equal(book.dot(lam, [B[i][j] for i in range(3)], zero), b[j]),
                      "lambda_agrees_on_basis")
        book.need(type(cert["columns"]) is list and len(cert["columns"]) == 32, "all_saved_columns")
        rows, selected, best = [], None, zero
        for j, raw in enumerate(cert["columns"]):
            book.need(type(raw) is dict and set(raw) == {"j", "c", "tau", "M", "gamma"}
                and type(raw["j"]) is int and raw["j"] == j, "column_order_and_fields")
            c = vector(raw["c"], r, book)
            tau, M, gamma = (book.read(raw[k]) for k in ("tau", "M", "gamma"))
            for i in range(3):
                book.need(book.equal(book.dot([B[i][k] for k in I], c, zero), B[i][j]),
                          "full_column_basis_equation")
            for k, chosen in enumerate(I):
                if chosen > j:
                    book.need(book.equal(c[k], zero), "lexicographic_column_basis_certificate")
            if j in I:
                for k, chosen in enumerate(I):
                    book.need(book.equal(c[k], one if chosen == j else zero), "basis_column_unit")
            expected_tau = book.sub(b[j], book.dot([b[k] for k in I], c, zero))
            book.need(book.equal(tau, expected_tau), "saved_tau_equation")
            book.need(book.equal(tau, book.sub(b[j],
                book.dot(lam, [B[i][j] for i in range(3)], zero))), "saved_lambda_residual")
            expected_M = one
            for value in c:
                value = book.absolute(value)
                if book.greater(value, expected_M):
                    expected_M = value
            book.need(book.equal(M, expected_M)
                and book.equal(gamma, book.div(book.absolute(tau), expected_M)), "saved_normalization_gamma")
            if book.greater(gamma, best):
                selected, best = j, gamma
            rows.append(dict(c=c, tau=tau, M=M))
            partial["checked_columns"] += 1
        book.need(cert["selected_j"] is None if selected is None else
                  type(cert["selected_j"]) is int and cert["selected_j"] == selected,
                  "max_gamma_smallest_j")
        verify = cert["verification"]
        book.need(type(verify) is dict and set(verify) == {"Bz", "root", "norm_inf", "support", "gamma"},
                  "verification_fields")
        old_root, old_norm, old_gamma = (book.read(verify[k]) for k in ("root", "norm_inf", "gamma"))
        book.need(book.equal(old_gamma, best), "saved_selected_gamma")
        if selected is None:
            book.need(saved["status"] == "inconclusive" and cert["z"] is None and verify["Bz"] is None
                and verify["support"] == [] and book.equal(old_root, zero)
                and book.equal(old_norm, zero), "inconclusive_is_not_Gamma_zero")
            for j in range(32):
                book.need(book.equal(book.dot(lam, [B[i][j] for i in range(3)], zero), b[j]),
                          "full_root_row_span")
            checked = dict(Bz=None, root=[0, 1], norm_inf=[0, 1], support=[])
        else:
            book.need(saved["status"] == "positive" and selected not in I, "positive_saved_status")
            z = vector(cert["z"], 32, book)
            old_Bz = vector(verify["Bz"], 3, book)
            chosen = rows[selected]
            sign = one if book.greater(chosen["tau"], zero) else book.neg(one)
            scale = book.div(sign, chosen["M"])
            expected_z = [zero for _ in range(32)]
            expected_z[selected] = scale
            for i, c in zip(I, chosen["c"]):
                expected_z[i] = book.neg(book.mul(scale, c))
            book.need(all(book.equal(x, y) for x, y in zip(z, expected_z)), "saved_selected_sparse_direction")
            Bz = [book.dot(row, z, zero) for row in B]
            root = book.dot(b, z, zero)
            norm, support = zero, []
            for j, value in enumerate(z):
                absolute = book.absolute(value)
                if book.greater(absolute, norm):
                    norm = absolute
                if not book.equal(value, zero):
                    support.append(j)
            book.need(all(book.equal(x, zero) and book.equal(x, y) for x, y in zip(Bz, old_Bz))
                and book.equal(root, best) and book.equal(root, old_root) and book.greater(root, zero)
                and book.equal(norm, one) and book.equal(norm, old_norm)
                and type(verify["support"]) is list and len(verify["support"]) <= 4
                and all(type(i) is int for i in verify["support"])
                and support == verify["support"] and len(support) <= r+1, "full_saved_direction_equations")
            checked = dict(Bz=[book.encode(x) for x in Bz], root=book.encode(root),
                norm_inf=book.encode(norm), support=support)
        book.time_check()
        return dict(schema="hepta.sparse-nullspace.check.v1", complete=True, passed=True,
            status=saved["status"], certified_rank=r, selected_j=selected,
            gamma=book.encode(best), equations=checked, partial=partial, cost=book.report(),
            constructor_cost_verified=False, Gamma_determined=False, failure=None)
    except Exception as error:
        result = stopped(book, error, partial)
        result.update(schema="hepta.sparse-nullspace.check.v1", passed=False,
            constructor_cost_verified=False, Gamma_determined=False)
        return result
