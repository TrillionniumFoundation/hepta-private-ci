#include "sqlite_owned_v7_internal.h"

int hso7_copy_row(hso7_session *s, hso7_row **output) {
    *output = NULL;
    int count = sqlite3_column_count(s->statement);
    if (count < 0 || (size_t)count > SIZE_MAX / sizeof(struct hso7_owned_cell))
        return HSO7_DATA_LOST;
    hso7_row *row = calloc(1, sizeof(*row));
    if (row == NULL) return HSO7_ALLOCATION;
    row->columns = (size_t)count;
    row->cells = calloc(row->columns, sizeof(*row->cells));
    if (row->columns != 0 && row->cells == NULL) {
        free(row); return HSO7_ALLOCATION;
    }
    int status = HSO7_OK;
    for (int i = 0; i < count; ++i) {
        struct hso7_owned_cell *cell = &row->cells[i];
        /* Preserve storage class before any conversion. The existing Rust
         * row decoder still decides type compatibility and UTF-8 errors. */
        cell->storage_class = sqlite3_column_type(s->statement, i);
        const void *bytes = NULL;
        int length = 0;
        switch (cell->storage_class) {
            case SQLITE_INTEGER:
                cell->integer = sqlite3_column_int64(s->statement, i); break;
            case SQLITE_FLOAT: {
                double value = sqlite3_column_double(s->statement, i);
                _Static_assert(sizeof(value) == sizeof(cell->real_bits), "binary64 required");
                memcpy(&cell->real_bits, &value, sizeof(value)); break;
            }
            case SQLITE_NULL: break;
            case SQLITE_TEXT:
                bytes = sqlite3_column_text(s->statement, i);
                if (bytes == NULL) {
                    /* Check immediately, before another SQLite call. Empty
                     * TEXT still has a terminator, unlike an empty BLOB. */
                    (void)sqlite3_errcode(s->database_handle);
                    status = HSO7_DATA_LOST; break;
                }
                length = sqlite3_column_bytes(s->statement, i);
                if (length == 0 && sqlite3_errcode(s->database_handle) == SQLITE_NOMEM)
                    status = HSO7_DATA_LOST;
                break;
            case SQLITE_BLOB:
                bytes = sqlite3_column_blob(s->statement, i);
                if (bytes == NULL && sqlite3_errcode(s->database_handle) == SQLITE_NOMEM) {
                    status = HSO7_DATA_LOST; break;
                }
                length = sqlite3_column_bytes(s->statement, i);
                if (length == 0 && sqlite3_errcode(s->database_handle) == SQLITE_NOMEM)
                    status = HSO7_DATA_LOST;
                break;
            default: status = HSO7_DATA_LOST; break;
        }
        if (status != HSO7_OK || length < 0 || (length != 0 && bytes == NULL)) {
            status = HSO7_DATA_LOST; break;
        }
        if (length != 0) {
            cell->bytes = malloc((size_t)length);
            if (cell->bytes == NULL) { status = HSO7_ALLOCATION; break; }
            memcpy(cell->bytes, bytes, (size_t)length);
        }
        cell->byte_count = (size_t)length;
    }
    if (status != HSO7_OK) { hso7_row_release(row); return status; }
    *output = row;
    return HSO7_OK;
}

size_t hso7_row_columns(const hso7_row *row) { return row == NULL ? 0 : row->columns; }
int hso7_row_cell(const hso7_row *row, size_t column, hso7_cell *out) {
    if (row == NULL || out == NULL || column >= row->columns) return HSO7_INVALID;
    const struct hso7_owned_cell *cell = &row->cells[column];
    *out = (hso7_cell){cell->storage_class, cell->integer, cell->real_bits,
                       cell->bytes, cell->byte_count};
    return HSO7_OK;
}
void hso7_row_release(hso7_row *row) {
    if (row == NULL) return;
    for (size_t i = 0; i < row->columns; ++i) free(row->cells[i].bytes);
    free(row->cells); free(row);
}
