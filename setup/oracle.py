"""Owner-only verdict on observations of the public interface."""
PAIRS = [[" Build ", "build"], ["Straße", "STRASSE"], ["A B", "AB"],
         ["ß", "ss"], ["I", "ı"], [" x", "x "], ["a", "b"]]


def expected(pair):
    a, b = pair
    if a.strip().casefold() == b.strip().casefold():
        return "duplicate"
    return {"lint": pair}
