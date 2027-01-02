"""Exact quadratic coefficients for alpha times saved output, never tanh(alpha z)."""
from fractions import Fraction as Q

SCALE_EXPONENT = 1074
SCALE = 1 << SCALE_EXPONENT


def count(work,name,amount=1):
    work[name] = work.get(name,0)+amount


def scaled_output_integer(word,work):
    count(work,"output_words_attempted")
    if (type(word) is not int or not 0 <= word < (1<<64)
            or (word & ((1<<63)-1)) > 0x3ff0000000000000):
        raise ValueError("finite binary64 output in [-1,1]")
    exponent = (word>>52)&2047
    fraction = word&((1<<52)-1)
    integer = fraction if exponent == 0 else ((1<<52)+fraction) << (exponent-1)
    if word>>63:
        integer = -integer
    if abs(integer).bit_length()>1075:
        raise ValueError("declared unit-output dyadic integer bound")
    count(work,"output_words_completed")
    return integer


def construct_output_rays(outputs,pcm,lengths,work,heartbeat):
    if (type(outputs) is not tuple or len(outputs)!=4
            or any(type(x) is not tuple or len(x)!=262144 for x in outputs)
            or type(pcm) is not tuple or len(pcm)!=262144
            or type(lengths) is not tuple or len(lengths)!=64
            or any(type(n) is not int or not 1<=n<=4096 for n in lengths)):
        raise ValueError("four fixed OOF arrays and original train masks")
    c=[]
    for i,n in enumerate(lengths):
        count(work,"target_rows_attempted")
        square=0
        for value in pcm[i*4096:i*4096+n]:
            count(work,"target_square_terms_attempted")
            if type(value) is not int or not -32768<=value<=32767:
                raise ValueError("signed16 PCM word")
            square += value*value
            count(work,"target_square_terms_completed")
        c.append(Q(square,n*(1<<30)))
        count(work,"target_rows_completed")
        heartbeat()
    c=tuple(c)
    y=tuple(-Q(1,4)-value/2 for value in c)
    rays=[]
    peak_dot=peak_square=peak_output=0
    for k,words in enumerate(outputs):
        count(work,"output_rays_attempted")
        a,q=[],[]
        for i,n in enumerate(lengths):
            count(work,"output_rows_attempted")
            dot=square=0
            for j in range(n):
                index=i*4096+j
                z=scaled_output_integer(words[index],work)
                count(work,"target_products_attempted")
                dot += pcm[index]*z
                count(work,"target_products_completed")
                count(work,"output_square_terms_attempted")
                square += z*z
                count(work,"output_square_terms_completed")
                peak_output=max(peak_output,abs(z).bit_length())
            peak_dot=max(peak_dot,abs(dot).bit_length())
            peak_square=max(peak_square,square.bit_length())
            if abs(dot).bit_length()>1102 or square.bit_length()>2161:
                raise ValueError("declared row-accumulator integer bound")
            a.append(Q(dot,n*(1<<15)*SCALE))
            q.append(Q(square,n*SCALE*SCALE))
            count(work,"output_rows_completed")
            heartbeat()
        rays.append({"index":k,"mse_C":c,"mse_A":tuple(a),"mse_Q":tuple(q),
                     "speech_y_zero":y,"speech_dy_zero":tuple(a)})
        count(work,"output_rays_completed")
    return tuple(rays),{
        "output_path":"alpha_times_stored_post_tanh_output",
        "mse_polynomial":"C - 2*alpha*A + alpha*alpha*Q",
        "atom_polynomial":"-1/4 - (C - 2*alpha*A + alpha*alpha*Q)/2",
        "scale_denominator_exponent":SCALE_EXPONENT,
        "valid_coordinates_per_ray":sum(lengths),
        "rays":4,"rows_per_ray":64,
        "peak_output_scaled_integer_bits":peak_output,
        "peak_row_dot_integer_bits":peak_dot,
        "peak_row_square_integer_bits":peak_square,
        "integer_bound_scope":"output integer and row accumulators only; not all Fraction temporaries",
        "new_model_calls":0,"new_tanh_calls":0,"new_fits_or_svd":0,
        "new_ndu_inverse_roots":0,"new_output_or_weight_file_written":False}
