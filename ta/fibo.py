RETRACEMENTS = (0.236, 0.382, 0.5, 0.618, 0.786)
EXTENSIONS = (1.0, 1.272, 1.618, 2.0, 2.618)


def retracements(start, end):
    """Pullback levels of the swing start -> end."""
    return {r: end - (end - start) * r for r in RETRACEMENTS}


def extensions(start, end):
    """Levels measured from the swing origin: 1.0 = swing end, above 1.0 goes beyond it."""
    return {e: start + (end - start) * e for e in EXTENSIONS}


def projection(a, b, c):
    """3-point extension: leg A->B projected from C."""
    return {e: c + (b - a) * e for e in EXTENSIONS}
