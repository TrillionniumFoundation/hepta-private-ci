"""Explicit numeric knowledge for typed Hepta skills; no inferred semantics."""

DIMENSION_NAMES = ("time", "length", "mass", "current", "temperature", "amount",
                   "luminous_intensity", "information", "resource", "utility")


def dimensions(**powers):
    return tuple(powers.get(name, 0) for name in DIMENSION_NAMES)


def catalog():
    """Return authored SI definitions, declared calibration and small algorithms.

    Unit coefficients map a number to its canonical quantity as scale*x+offset.
    Product coefficients are [gain, exponent_1, exponent_2, exponent_3].
    Linear coefficients are [bias, coefficient_1, coefficient_2, coefficient_3].
    Calibration and utility prices are explicit task choices, not physical facts.
    """
    d = dimensions
    unit_groups = [
        (d(), [("one", 1, 0)]),
        (d(time=1), [("second", 1, 0), ("millisecond", 1e-3, 0),
                     ("microsecond", 1e-6, 0), ("minute", 60, 0), ("hour", 3600, 0),
                     ("sensor_tick", .01, 0)]),
        (d(length=1), [("metre", 1, 0), ("centimetre", .01, 0),
                       ("millimetre", .001, 0), ("kilometre", 1000, 0),
                       ("sensor_length", .001, 0)]),
        (d(mass=1), [("kilogram", 1, 0), ("gram", .001, 0)]),
        (d(current=1), [("ampere", 1, 0), ("milliampere", .001, 0)]),
        (d(temperature=1), [("kelvin", 1, 0), ("celsius", 1, 273.15),
                            ("fahrenheit", 5/9, 273.15 - 32*5/9)]),
        (d(amount=1), [("mole", 1, 0)]),
        (d(luminous_intensity=1), [("candela", 1, 0)]),
        (d(time=-1), [("hertz", 1, 0), ("per_minute", 1/60, 0)]),
        (d(length=1, time=-1), [("metre_per_second", 1, 0),
                               ("kilometre_per_hour", 1/3.6, 0)]),
        (d(length=1, time=-2), [("metre_per_second_squared", 1, 0)]),
        (d(length=2), [("square_metre", 1, 0)]),
        (d(length=3), [("cubic_metre", 1, 0)]),
        (d(mass=1, length=1, time=-2), [("newton", 1, 0)]),
        (d(mass=1, length=2, time=-2), [("joule", 1, 0), ("watt_hour", 3600, 0),
                                      ("kilowatt_hour", 3600000, 0)]),
        (d(mass=1, length=2, time=-3), [("watt", 1, 0), ("kilowatt", 1000, 0)]),
        (d(mass=1, length=-1, time=-2), [("pascal", 1, 0), ("kilopascal", 1000, 0)]),
        (d(current=1, time=1), [("coulomb", 1, 0)]),
        (d(mass=1, length=2, time=-3, current=-1), [("volt", 1, 0)]),
        (d(mass=1, length=2, time=-3, current=-2), [("ohm", 1, 0)]),
        (d(information=1), [("bit", 1, 0), ("byte", 8, 0), ("kibibyte", 8192, 0),
                            ("mebibyte", 8388608, 0)]),
        (d(resource=1), [("resource", 1, 0)]),
        (d(resource=1, time=-1), [("resource_per_second", 1, 0)]),
        (d(utility=1), [("utility", 1, 0)]),
    ]
    entries = []
    for unit_dimensions, units in unit_groups:
        for name, scale, offset in units:
            entries.append(dict(name=name, kind="unit", dimensions=unit_dimensions,
                                coefficients=(scale, offset, 0, 0),
                                editable=name.startswith("sensor_"),
                                provenance="declared calibration" if name.startswith("sensor_")
                                else "explicit SI or binary-unit definition"))
    by_name = {item["name"]: item for item in entries}
    laws = [
        ("energy", "product", ("watt", "second"), "joule", (1, 1, 1, 0)),
        ("power", "product", ("joule", "second"), "watt", (1, 1, -1, 0)),
        ("speed", "product", ("metre", "second"), "metre_per_second", (1, 1, -1, 0)),
        ("distance", "product", ("metre_per_second", "second"), "metre", (1, 1, 1, 0)),
        ("acceleration", "product", ("metre_per_second", "second"), "metre_per_second_squared", (1, 1, -1, 0)),
        ("force", "product", ("kilogram", "metre_per_second_squared"), "newton", (1, 1, 1, 0)),
        ("area", "product", ("metre", "metre"), "square_metre", (1, 1, 1, 0)),
        ("volume", "product", ("square_metre", "metre"), "cubic_metre", (1, 1, 1, 0)),
        ("pressure", "product", ("newton", "square_metre"), "pascal", (1, 1, -1, 0)),
        ("charge", "product", ("ampere", "second"), "coulomb", (1, 1, 1, 0)),
        ("voltage", "product", ("watt", "ampere"), "volt", (1, 1, -1, 0)),
        ("resistance", "product", ("volt", "ampere"), "ohm", (1, 1, -1, 0)),
        ("kinetic_energy", "product", ("kilogram", "metre_per_second"), "joule", (.5, 1, 2, 0)),
        ("hazard_exposure", "product", ("hertz", "second"), "one", (1, 1, 1, 0)),
        ("resource_usage", "product", ("resource_per_second", "second"), "resource", (1, 1, 1, 0)),
        ("budget_margin", "linear", ("resource", "resource", "resource"), "resource", (0, 1, -1, -1)),
        ("deadline_slack", "linear", ("second", "second", "second"), "second", (0, 1, -1, -1)),
        ("execution_cost", "linear", ("second", "joule", "resource"), "utility", (0, .05, .002, .1)),
        ("discounted_value", "linear", ("utility", "utility", "utility"), "utility", (0, 1, .95, -.25)),
    ]
    for name, kind, inputs, output, coefficients in laws:
        entries.append(dict(name=name, kind=kind, inputs=inputs,
                            input_dimensions=tuple(by_name[u]["dimensions"] for u in inputs),
                            dimensions=by_name[output]["dimensions"], coefficients=coefficients,
                            editable=name in ("execution_cost", "discounted_value"),
                            nonnegative_inputs=name in ("hazard_exposure", "resource_usage", "execution_cost"),
                            provenance="declared task objective" if name in ("execution_cost", "discounted_value")
                            else "explicit dimensional algebra"))
    return entries
