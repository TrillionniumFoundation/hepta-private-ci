#include <math.h>
#include <stddef.h>

/* Both arrays are private, contiguous row-major copies. Rows are work space.
   Return the first failing pivot, counting from one. The caller discards on failure. */
size_t edit_rows(double *restrict upper, double *restrict work, size_t width,
                 size_t count, int sign) {
    for (size_t i = 0; i < count; ++i) {
        double *x = work + i*width;
        for (size_t k = 0; k < width; ++k) {
            double *row = upper + k*width;
            const double d = row[k], t = x[k];
            if (!(d > 0.) || !isfinite(d) || !isfinite(t)) return k+1;
            if (t == 0.) continue;
            if (sign < 0 && !(fabs(t) < d)) return k+1;
            const double updated = sign > 0 ? hypot(d, t) :
                sqrt((d-fabs(t))*(d+fabs(t)));
            if (!(updated > 0.) || !isfinite(updated)) return k+1;
            const double c = d/updated, s = t/updated, signed_s = sign*s;
            row[k] = updated;
            for (size_t j = k+1; j < width; ++j) {
                const double r = row[j], z = x[j];
                row[j] = c*r + signed_s*z;
                x[j] = c*z - s*r;
            }
        }
    }
    return 0;
}
