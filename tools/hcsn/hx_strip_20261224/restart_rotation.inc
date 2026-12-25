if (op == 4 || op == 5) {
        // One worker consumes a pair of complete row paths. The odd worker is inactive.
        if ((worker / d) & 1)
            return;
        const float cs = 9.f / 25.f, sn = 4.f * sqrtf(34.f) / 25.f;
        Params p(coeff);
        float other_h = 0.f, other_m = 0.f;
        for (int step = 0; step < t; step++) {
            const int i = base + step * d;
            const int j = i + t * d;
            float u = x[i], v = x[j];
            if (op == 4) {
                float dummy;
                const float a = unprice(u, p, dummy) - h;
                const float b = unprice(v, p, dummy) - other_h;
                u = cs * a + sn * b;
                v = cs * b - sn * a;
                out[i] = u;
                out[j] = v;
            } else {
                out[i] = price(cs * u - sn * v + h, p, 1).q;
                out[j] = price(sn * u + cs * v + other_h, p, 1).q;
            }
            // The next history is the unrotated counterfactual, not the observed price.
            auto a = features(coeff + 7, price(u + h, p, 1).z, 0);
            auto b = features(coeff + 7, price(v + other_h, p, 1).z, 0);
            m = .875f * m + .125f * a.c;
            other_m = .875f * other_m + .125f * b.c;
            h = .24f * a.p - .25f * m;
            other_h = .24f * b.p - .25f * other_m;
        }
        return;
    }
