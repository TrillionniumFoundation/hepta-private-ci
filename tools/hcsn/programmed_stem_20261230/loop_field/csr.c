#include <stddef.h>
#include <stdint.h>

/* Plain CSR times a contiguous int64 batch. No decoding or task-specific terms. */
void loop_field_matmul(int rows, int width, const int32_t *indptr,
                       const int32_t *indices, const int64_t *data,
                       const int64_t *input, int64_t *output)
{
    for (int i = 0; i < rows; ++i) {
        int64_t *restrict row = output + (size_t)i * width;
        for (int k = indptr[i]; k < indptr[i+1]; ++k) {
            const int64_t *restrict x = input + (size_t)indices[k] * width;
            const int64_t coef = data[k];
            for (int j = 0; j < width; ++j)
                row[j] += coef * x[j];
        }
    }
}
