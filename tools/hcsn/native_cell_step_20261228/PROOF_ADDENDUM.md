# Explicit positivity and row sums after independent review

This explanatory addition follows the completed qualification and leaves its
frozen THEORY.md and executable source bytes unchanged. It strengthens the
presentation of the same bounds; it changes no algorithm or numeric contract.

For a=beta*t and b=lambda*t, nonnegative rates give

    D(a,b)=integral_0^1 exp(-a*(1-u)-b*u) du
          <= integral_0^1 exp(-a*(1-u)) du = phi(a).

Therefore g=(beta/4)*h*t*D(a,b) <= (h/4)*(1-db). The offset can be written

    rb=(1-db)*(3c+9p)/16 + e*((h/4)*(1-db)-g) >= 0.

This is an explicit algebraic proof of the nonnegative offset used to justify
unsigned saturation. Since e is in [0,1], c,p,h are in [0,1], the boundary row
sum including its offset satisfies

    db+g+rb
      = db+(1-db)*(3c+9p)/16+e*(h/4)*(1-db)+g*(1-e)
      <= db+(1-db)*(3/4+h/4)
      <= 1.

The ready row is da+ra=da+(1-da)*e<=1. The linear boundary row obeys

    db+g <= db+(h/4)*(1-db) <= 1/4+(3/4)*db.

Together with the duration lower bound these yield the same contraction
constants in THEORY.md. Directed interval lower endpoints and final flooring
preserve all these coefficient inequalities. No extra native test or change of
interpretation of the finite evidence is needed for this algebraic refinement.
