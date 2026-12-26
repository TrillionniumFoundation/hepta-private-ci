/* Detached values for the pinned original owned-String/i64 decoding path.
 * Included only by hia_sqlite_bridge.c. No SQLite handle escapes this file.
 */
typedef struct {
    int storage_type, copy_status;
    int64_t integer;
    unsigned char *text;
    size_t bytes;
} hsb_owned_cell;
struct hsb_row {
    uint32_t statement_id;
    size_t count;
    hsb_owned_cell cells[12];
};

static const hsb_reconcile_spec *reconcile_spec(uint32_t id) {
    for (size_t i = 0; i != 10; ++i)
        if (hsb_reconcile_specs[i].id == id) return &hsb_reconcile_specs[i];
    return NULL;
}
const char *hsb_reconcile_column_name(enum hsb_reconcile_statement_id id, size_t column) {
    const hsb_reconcile_spec *spec = reconcile_spec((uint32_t)id);
    return spec == NULL || column >= spec->column_count ? NULL : spec->column_names[column];
}
void hsb_row_release(hsb_row *row) {
    if (row == NULL) return;
    for (size_t i = 0; i != row->count; ++i) free(row->cells[i].text);
    free(row);
}
size_t hsb_row_column_count(const hsb_row *row) { return row == NULL ? 0 : row->count; }
uint32_t hsb_row_statement_id(const hsb_row *row) { return row == NULL ? 0 : row->statement_id; }

static int decode_error(hsb_decode_error *error, size_t column, int storage, int status) {
    if (error != NULL) {
        memset(error, 0, sizeof(*error));
        error->status = status;
        error->column_index = column;
        error->actual_sqlite_storage_type = storage;
        error->utf8_error_bytes = -1;
    }
    return status;
}
static const hsb_owned_cell *row_cell(const hsb_row *row, size_t index, hsb_decode_error *error) {
    if (row == NULL || index >= row->count) {
        decode_error(error, index, 0, HSB_DATA_COLUMN_RANGE);
        return NULL;
    }
    decode_error(error, index, row->cells[index].storage_type, HSB_DATA_OK);
    return &row->cells[index];
}
int hsb_row_storage_type(const hsb_row *row, size_t index, int *out) {
    if (out == NULL) return HSB_DATA_ARGUMENT;
    const hsb_owned_cell *cell = row_cell(row, index, NULL);
    if (cell == NULL) return HSB_DATA_COLUMN_RANGE;
    *out = cell->storage_type;
    return HSB_DATA_OK;
}

/* Rust str::from_utf8-compatible validation metadata, including incomplete
 * trailing sequences. Embedded NUL is valid UTF-8; business checks run later.
 */
static int decode_utf8(const unsigned char *bytes, size_t count,
                       size_t *valid_up_to, int *error_bytes) {
    size_t at = 0;
    while (at < count) {
        unsigned char first = bytes[at];
        if (first < 0x80) { ++at; continue; }
        unsigned int width;
        unsigned char second_min = 0x80, second_max = 0xbf;
        if (first >= 0xc2 && first <= 0xdf) width = 2;
        else if (first >= 0xe0 && first <= 0xef) {
            width = 3;
            if (first == 0xe0) second_min = 0xa0;
            if (first == 0xed) second_max = 0x9f;
        } else if (first >= 0xf0 && first <= 0xf4) {
            width = 4;
            if (first == 0xf0) second_min = 0x90;
            if (first == 0xf4) second_max = 0x8f;
        } else { *valid_up_to = at; *error_bytes = 1; return 0; }
        for (unsigned int offset = 1; offset != width; ++offset) {
            if (offset >= count - at) {
                *valid_up_to = at; *error_bytes = -1; return 0;
            }
            unsigned char next = bytes[at + offset];
            unsigned char lower = offset == 1 ? second_min : 0x80;
            unsigned char upper = offset == 1 ? second_max : 0xbf;
            if (next < lower || next > upper) {
                *valid_up_to = at; *error_bytes = (int)offset; return 0;
            }
        }
        at += width;
    }
    return 1;
}
int hsb_row_read_i64(const hsb_row *row, size_t index, int64_t *out, hsb_decode_error *error) {
    if (out == NULL) return decode_error(error, index, 0, HSB_DATA_ARGUMENT);
    const hsb_owned_cell *cell = row_cell(row, index, error);
    if (cell == NULL) return HSB_DATA_COLUMN_RANGE;
    if (cell->storage_type != SQLITE_INTEGER && cell->storage_type != SQLITE_NULL)
        return decode_error(error, index, cell->storage_type, HSB_DATA_TYPE_MISMATCH);
    if (cell->copy_status != HSB_DATA_OK)
        return decode_error(error, index, cell->storage_type, cell->copy_status);
    /* SQLx Row::try_get skips compatible() for NULL, then SQLite int64(NULL)=0. */
    *out = cell->storage_type == SQLITE_NULL ? 0 : cell->integer;
    return HSB_DATA_OK;
}
int hsb_row_read_optional_i64(const hsb_row *row, size_t index, int *is_null,
                              int64_t *out, hsb_decode_error *error) {
    if (is_null == NULL || out == NULL) return decode_error(error, index, 0, HSB_DATA_ARGUMENT);
    const hsb_owned_cell *cell = row_cell(row, index, error);
    if (cell == NULL) return HSB_DATA_COLUMN_RANGE;
    if (cell->storage_type == SQLITE_NULL) { *is_null = 1; *out = 0; return HSB_DATA_OK; }
    int status = hsb_row_read_i64(row, index, out, error);
    if (status == HSB_DATA_OK) *is_null = 0;
    return status;
}
int hsb_row_read_text(const hsb_row *row, size_t index, hsb_text_view *out, hsb_decode_error *error) {
    static const unsigned char empty[] = "";
    if (out == NULL) return decode_error(error, index, 0, HSB_DATA_ARGUMENT);
    const hsb_owned_cell *cell = row_cell(row, index, error);
    if (cell == NULL) return HSB_DATA_COLUMN_RANGE;
    if (cell->storage_type != SQLITE_TEXT && cell->storage_type != SQLITE_NULL)
        return decode_error(error, index, cell->storage_type, HSB_DATA_TYPE_MISMATCH);
    if (cell->copy_status != HSB_DATA_OK)
        return decode_error(error, index, cell->storage_type, cell->copy_status);
    size_t good = 0;
    int bad = -1;
    if (!decode_utf8(cell->text, cell->bytes, &good, &bad)) {
        decode_error(error, index, cell->storage_type, HSB_DATA_INVALID_UTF8);
        if (error != NULL) { error->utf8_valid_up_to = good; error->utf8_error_bytes = bad; }
        return HSB_DATA_INVALID_UTF8;
    }
    out->data = cell->bytes == 0 ? empty : cell->text;
    out->bytes = cell->bytes;
    return HSB_DATA_OK;
}

int hsb_row_read_text_bytes(const hsb_row *row, size_t index, hsb_text_view *out, hsb_decode_error *error) {
    static const unsigned char empty[] = "";
    if (out == NULL) return decode_error(error, index, 0, HSB_DATA_ARGUMENT);
    const hsb_owned_cell *cell = row_cell(row, index, error);
    if (cell == NULL) return HSB_DATA_COLUMN_RANGE;
    if (cell->storage_type != SQLITE_TEXT && cell->storage_type != SQLITE_NULL)
        return decode_error(error, index, cell->storage_type, HSB_DATA_TYPE_MISMATCH);
    if (cell->copy_status != HSB_DATA_OK)
        return decode_error(error, index, cell->storage_type, cell->copy_status);
    out->data = cell->bytes == 0 ? empty : cell->text;
    out->bytes = cell->bytes;
    return HSB_DATA_OK;
}

/* Duplicate all SQLite values before inspecting them, like SqliteRow::current.
 * Every duplicate is freed before the STEPPING ACK; only copied bytes survive.
 * OOM and malformed-provider failures are explicit adapter statuses, not a
 * claim to reproduce Rust allocation panic or its complete Error display text.
 */
static int copy_reconcile_row(sqlite3_stmt *statement, const hsb_reconcile_spec *spec, hsb_row **out) {
    *out = NULL;
    int count = sqlite3_column_count(statement);
    if (spec == NULL || count < 0 || (size_t)count != spec->column_count || count > 12)
        return HSB_DATA_SQL_SHAPE;
    hsb_row *row = calloc(1, sizeof(*row));
    if (row == NULL) return HSB_DATA_ALLOCATION_FAILED;
    row->statement_id = spec->id;
    row->count = (size_t)count;
    sqlite3_value *values[12] = {NULL};
    int status = HSB_DATA_OK;
    for (size_t i = 0; i != row->count; ++i) {
        sqlite3_value *borrowed = sqlite3_column_value(statement, (int)i);
        if (borrowed == NULL || (values[i] = sqlite3_value_dup(borrowed)) == NULL) {
            status = HSB_DATA_VALUE_SNAPSHOT_FAILED;
            goto release_values;
        }
    }
    for (size_t i = 0; i != row->count; ++i) {
        hsb_owned_cell *cell = &row->cells[i];
        cell->storage_type = sqlite3_value_type(values[i]);
        if (cell->storage_type == SQLITE_INTEGER) cell->integer = sqlite3_value_int64(values[i]);
        else if (cell->storage_type == SQLITE_TEXT) {
            /* Same bytes-before-blob ordering as the locked SQLx ValueHandle. */
            int bytes = sqlite3_value_bytes(values[i]);
            if (bytes < 0) { cell->copy_status = HSB_DATA_VALUE_BYTES_UNAVAILABLE; continue; }
            if (bytes == 0) continue;
            const void *source = sqlite3_value_blob(values[i]);
            if (source == NULL) { cell->copy_status = HSB_DATA_VALUE_BYTES_UNAVAILABLE; continue; }
            cell->text = malloc((size_t)bytes);
            if (cell->text == NULL) { cell->copy_status = HSB_DATA_ALLOCATION_FAILED; continue; }
            memcpy(cell->text, source, (size_t)bytes);
            cell->bytes = (size_t)bytes;
        }
        /* NULL remains distinct. Other classes remain type-mismatch facts;
         * do not coerce them into TEXT/INTEGER before the requested getter. */
    }
release_values:
    for (size_t i = 0; i != row->count; ++i) if (values[i] != NULL) sqlite3_value_free(values[i]);
    if (status != HSB_DATA_OK) { hsb_row_release(row); return status; }
    *out = row;
    return HSB_DATA_OK;
}
