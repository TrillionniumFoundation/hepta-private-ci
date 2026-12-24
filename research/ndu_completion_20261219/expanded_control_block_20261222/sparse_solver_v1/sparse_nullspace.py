"""Construct one sparse nullspace certificate for an explicit rational 3 x 32 input."""
from rational_budget import Book, inputs, stopped


def first_basis(vectors, book, zero):
    selected, echelon = [], []
    for j, original in enumerate(vectors):
        book.tick("basis_vector")
        value = list(original)
        for pivot, old in echelon:
            scale = value[pivot]
            value = [book.sub(x, book.mul(scale, y)) for x, y in zip(value, old)]
        pivot = next((k for k, x in enumerate(value) if not book.equal(x, zero)), None)
        if pivot is not None:
            scale = value[pivot]
            echelon.append((pivot, [book.div(x, scale) for x in value]))
            selected.append(j)
    return selected


def inverse(A, book, zero, one):
    size = len(A)
    rows = [list(row) + [one if i == j else zero for j in range(size)]
            for i, row in enumerate(A)]
    for k in range(size):
        book.tick("inverse_pivot")
        pivot = next((i for i in range(k, size) if not book.equal(rows[i][k], zero)), None)
        book.need(pivot is not None, "selected_square_basis_is_invertible")
        rows[k], rows[pivot] = rows[pivot], rows[k]
        scale = rows[k][k]
        rows[k] = [book.div(x, scale) for x in rows[k]]
        for i in range(size):
            if i != k:
                scale = rows[i][k]
                rows[i] = [book.sub(x, book.mul(scale, y)) for x, y in zip(rows[i], rows[k])]
    return [row[size:] for row in rows]


def solve(document):
    book = Book("construct_sparse_nullspace")
    partial = dict(I=None, J=None, completed_columns=[])
    try:
        B, b, zero, one = inputs(document, book)
        I = first_basis([[B[i][j] for i in range(3)] for j in range(32)], book, zero)
        J = first_basis([[B[i][j] for j in I] for i in range(3)], book, zero)
        partial.update(I=I, J=J)
        rank = len(I)
        book.need(len(J) == rank <= 3, "same_column_row_rank")
        A = [[B[i][j] for j in I] for i in J]
        inv = inverse(A, book, zero, one)
        row_coordinates = [[book.dot([B[i][j] for j in I],
            [inv[k][t] for k in range(rank)], zero) for t in range(rank)] for i in range(3)]
        root_coordinates = [book.dot([b[j] for j in I],
            [inv[k][t] for k in range(rank)], zero) for t in range(rank)]
        lam = [zero for _ in range(3)]
        for i, value in zip(J, root_coordinates):
            lam[i] = value
        columns = []
        best_j, best_gamma = None, zero
        for j in range(32):
            c = [book.dot(row, [B[i][j] for i in J], zero) for row in inv]
            tau = book.sub(b[j], book.dot([b[i] for i in I], c, zero))
            M = one
            for value in c:
                absolute = book.absolute(value)
                if book.greater(absolute, M):
                    M = absolute
            gamma = book.div(book.absolute(tau), M)
            columns.append(dict(j=j, c=c, tau=tau, M=M, gamma=gamma))
            partial["completed_columns"].append(j)
            if book.greater(gamma, best_gamma):
                best_j, best_gamma = j, gamma
        z, Bz, root, norm, support = None, None, zero, zero, []
        if best_j is not None:
            book.need(best_j not in I, "positive_direction_is_nonbasis_column")
            selected = columns[best_j]
            sign = one if book.greater(selected["tau"], zero) else book.neg(one)
            scale = book.div(sign, selected["M"])
            z = [zero for _ in range(32)]
            z[best_j] = scale
            for i, c in zip(I, selected["c"]):
                z[i] = book.neg(book.mul(scale, c))
            Bz = [book.dot(row, z, zero) for row in B]
            root = book.dot(b, z, zero)
            for j, value in enumerate(z):
                absolute = book.absolute(value)
                if book.greater(absolute, norm):
                    norm = absolute
                if not book.equal(value, zero):
                    support.append(j)
            book.need(all(book.equal(x, zero) for x in Bz)
                and book.equal(root, best_gamma) and book.greater(root, zero)
                and book.equal(norm, one) and len(support) <= rank+1, "constructed_full_equalities")
        else:
            book.need(all(book.equal(book.dot(lam, [B[i][j] for i in range(3)], zero), b[j])
                          for j in range(32)), "inconclusive_root_row_span_certificate")
        enc = book.encode
        certificate = dict(rank=rank, I=I, J=J,
            basis_rule="ascending_independent_columns_then_ascending_independent_rows",
            inverse=[[enc(x) for x in row] for row in inv],
            row_coordinates=[[enc(x) for x in row] for row in row_coordinates],
            row_span_lambda=[enc(x) for x in lam],
            columns=[dict(j=row["j"], c=[enc(x) for x in row["c"]],
                tau=enc(row["tau"]), M=enc(row["M"]), gamma=enc(row["gamma"])) for row in columns],
            selection_rule="largest_gamma_then_smallest_j", selected_j=best_j,
            z=None if z is None else [enc(x) for x in z],
            verification=dict(Bz=None if Bz is None else [enc(x) for x in Bz],
                root=enc(root), norm_inf=enc(norm), support=support, gamma=enc(best_gamma)),
            Gamma_determined=False, real_model_or_endpoint_evaluated=False)
        book.time_check()
        return dict(schema="hepta.sparse-nullspace.result.v1", complete=True,
            status="positive" if best_j is not None else "inconclusive",
            certificate=certificate, partial=partial, cost=book.report(), failure=None)
    except Exception as error:
        return stopped(book, error, partial)
