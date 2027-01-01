#!/usr/bin/env python3
"""unitnorm — number + unit pairs of a text, and whether a claim's units agree with its source.

WHY. `citecheck.numeric_mismatch` compares numbers only, so a claim of "200 nm" over a source that
says "200 um" passed every machine check. A unit is as determinable as the number beside it, as long
as the vocabulary is closed: this module reads a unit only when it is in UNITS below, and says
nothing about any other word.

WHAT IT RULES ON. For a claim number whose value the source text also carries:
  same      some occurrence in the source carries the same unit, or a ratio of the same size
            (0.8 A/W and 0.8 mA/mW)                                                -> silent
  conflict  no occurrence does, and some occurrence carries another unit of the SAME DIMENSION
            (nm against um, V against mV), or the same unit per another one (dB/cm against dB/m)
                                                                                   -> "conflict"
  weak      a conflict that has an innocent reading: the pair is one a PDF text layer is known to
            swap (mu lost: um/mm; Omega read as W), a level (dB against dBm) or a temperature step
            (10 K against 10 degC: the same step, another temperature); the "per" part is
            there on one side only; or two quantities share the number, seen when the claim carries
            the source's pair as well ("10 nm oxide on 10 um wide devices") or the caller's
            `elsewhere` text carries the claim's pair                              -> "weak"
  silent    no readable unit on either side, or only units (or ratios) of another dimension: not ruled on.
            Another dimension means another quantity that happens to share the number ("1.55 um" and
            "1.55 dB" in one paper), and the claim's own unit then usually sits in a table header.
            Measured 2026-12-22 on the spans of 890 stored ledger rows: 2 such pairs, both correct
            claims; 1 pair of one dimension, a mu that OCR read as p (weak).
The caller decides severity: citecheck FAILs a `conflict` inside the quoted support span and WARNs
the rest (against the whole text the number may belong to a table whose unit sits in its header).

NOT READ, so silent: a third factor ("cm^2/V/s" is read as far as its second one), a power of ten, a unit
spelled in a way that is not in UNITS, a unit that stands in a table header.

A range or list hands its unit to every member ("5, 10 or 15 nm"), the same rule citecheck applies
to a lone digit. A value converted on purpose has a different number, so it never reaches this check.

EXTENDING: a new unit is one entry in UNITS (canonical name -> spellings) and its place and size in
_DIMENSIONS (selfcheck names a unit with none); add a selfcheck case with it. A new kind of PDF glyph confusion is one pair in CONFUSABLE.
review-when: a real run cites a unit that is not in UNITS (it goes unchecked, silently).
"""
from __future__ import annotations

import math
import re

from spannorm import for_numbers

UNITS: dict[str, tuple[str, ...]] = {
    # length
    "km": ("km",), "m": ("m", "metre", "metres", "meter", "meters"), "cm": ("cm",),
    "mm": ("mm", "millimetre", "millimetres", "millimeter", "millimeters"),
    "um": ("μm", "um", "micron", "microns", "micrometre", "micrometres", "micrometer", "micrometers"),
    "nm": ("nm", "nanometre", "nanometres", "nanometer", "nanometers"), "pm": ("pm",),
    "angstrom": ("å", "Å", "angstrom", "angstroms"),
    # time, frequency
    "h": ("h", "hr", "hrs", "hour", "hours"), "min": ("min", "mins", "minute", "minutes"),
    "s": ("s", "sec", "second", "seconds"), "ms": ("ms",), "us": ("μs", "us"), "ns": ("ns",),
    "ps": ("ps",), "fs": ("fs",), "day": ("day", "days"), "week": ("week", "weeks"),
    "month": ("month", "months"), "year": ("year", "years", "yr", "yrs"),
    "Hz": ("Hz",), "kHz": ("kHz",), "MHz": ("MHz",), "GHz": ("GHz",), "THz": ("THz",),
    # energy, power, level
    "eV": ("eV",), "meV": ("meV",), "keV": ("keV",), "MeV": ("MeV",),
    "J": ("J",), "mJ": ("mJ",), "uJ": ("μJ", "uJ"), "nJ": ("nJ",), "pJ": ("pJ", "pj"), "fJ": ("fJ", "fj"), "aJ": ("aJ",),
    "W": ("W",), "kW": ("kW",), "MW": ("MW",), "mW": ("mW",), "uW": ("μW", "uW"), "nW": ("nW",),
    "dB": ("dB",), "dBm": ("dBm",),
    # electrical, magnetic
    "V": ("V", "volt", "volts"), "mV": ("mV",), "kV": ("kV",), "MV": ("MV",), "A": ("A",), "kA": ("kA",), "mA": ("mA",), "uA": ("μA", "uA"),
    "nA": ("nA",), "pA": ("pA",), "ohm": ("Ω", "ohm", "ohms", "Ohm", "Ohms"),
    "kohm": ("kΩ", "kohm", "kOhm"), "Mohm": ("MΩ", "Mohm", "MOhm"), "F": ("F",), "uF": ("μF", "uF"),
    "nF": ("nF",), "pF": ("pF",), "fF": ("fF",), "T": ("T", "Tesla", "tesla"),
    # temperature, angle, share
    "K": ("K",), "degC": ("°C", "° C", "◦C", "◦ C", "∘C", "∘ C", "oC", "o C", "C", "degC", "deg C"),   # NFKC turns the ordinal º into o
    "deg": ("°", "◦", "∘", "deg", "degree", "degrees"),
    "%": ("%", "percent", "per cent"),
    # pressure, mass, flow, amount
    "Pa": ("Pa",), "kPa": ("kPa",), "MPa": ("MPa",), "GPa": ("GPa",), "Torr": ("Torr", "torr"),
    "mTorr": ("mTorr", "mtorr"), "bar": ("bar",), "mbar": ("mbar",), "kg": ("kg",), "g": ("g",), "mg": ("mg",),
    "ug": ("μg", "ug"), "sccm": ("sccm",), "rpm": ("rpm",), "ppm": ("ppm",), "ppb": ("ppb",),
}
# one dict per dimension: unit -> its size in the dimension's first-named SI unit (or in any common one)
_DIMENSIONS = ({"km": 1e3, "m": 1, "cm": 1e-2, "mm": 1e-3, "um": 1e-6, "nm": 1e-9, "pm": 1e-12, "angstrom": 1e-10},
               {"h": 3600, "min": 60, "s": 1, "ms": 1e-3, "us": 1e-6, "ns": 1e-9, "ps": 1e-12, "fs": 1e-15,
                "day": 86400, "week": 604800, "month": 2.63e6, "year": 3.156e7},
               {"Hz": 1, "kHz": 1e3, "MHz": 1e6, "GHz": 1e9, "THz": 1e12},
               {"eV": 1.602e-19, "meV": 1.602e-22, "keV": 1.602e-16, "MeV": 1.602e-13,
                "J": 1, "mJ": 1e-3, "uJ": 1e-6, "nJ": 1e-9, "pJ": 1e-12, "fJ": 1e-15, "aJ": 1e-18},
               {"W": 1, "kW": 1e3, "MW": 1e6, "mW": 1e-3, "uW": 1e-6, "nW": 1e-9}, {"dB": 1, "dBm": 1}, {"V": 1, "mV": 1e-3, "kV": 1e3, "MV": 1e6},
               {"A": 1, "kA": 1e3, "mA": 1e-3, "uA": 1e-6, "nA": 1e-9, "pA": 1e-12}, {"ohm": 1, "kohm": 1e3, "Mohm": 1e6},
               {"F": 1, "uF": 1e-6, "nF": 1e-9, "pF": 1e-12, "fF": 1e-15}, {"T": 1}, {"K": 1, "degC": 1}, {"deg": 1},
               {"%": 1e-2, "ppm": 1e-6, "ppb": 1e-9},
               {"Pa": 1, "kPa": 1e3, "MPa": 1e6, "GPa": 1e9, "Torr": 133.3, "mTorr": 0.1333, "bar": 1e5, "mbar": 100},
               {"kg": 1, "g": 1e-3, "mg": 1e-6, "ug": 1e-9}, {"sccm": 1}, {"rpm": 1})
DIM = {u: i for i, dim in enumerate(_DIMENSIONS) for u in dim}
SIZE = {u: size for dim in _DIMENSIONS for u, size in dim.items()}
_CANON = {sp: canon for canon, sps in UNITS.items() for sp in sps}
_ALT = "|".join(sorted((re.escape(s) for s in _CANON), key=len, reverse=True))
# pairs a PDF text layer is known to swap: a lost mu ("mm", or OCR's "pm": "within 5.0 pm alignment
# window", seen in a research-project run) and Omega set in Symbol ("W")
CONFUSABLE = {frozenset(p) for p in (("um", "mm"), ("um", "m"), ("um", "pm"), ("us", "ms"), ("us", "s"), ("uW", "mW"), ("uW", "W"),
                                     ("uA", "mA"), ("uA", "A"), ("uJ", "mJ"), ("uJ", "J"), ("uF", "F"), ("ug", "mg"),
                                     ("ohm", "W"), ("kohm", "kW"), ("deg", "degC"),
                                     # not glyphs: a ratio and a level in one sentence, a step and a temperature
                                     ("dB", "dBm"), ("K", "degC"))}

THOUSANDS = re.compile(r"[-+]?[1-9]\d{0,2}(,\d{3})+(\.\d+)?")      # "0,697" is a decimal comma (IEC prints it so)
NUM = r"[-+−]?\d+(?:[.,]\d+)*(?:\s*[eE][-+]?\d+)?"
_POW = r"(?:\s*[x×·*]\s*10\s*\^?\s*[-−+]?\d+)?"
_JOIN = r"(?:[-–—−]|±|\+/-|,|;|/|\bup\s+to\b|\bto\b|\band\b|\bor\b)"
_LIST = rf"(?:\s*(?:{_JOIN}\s*)+\d+(?:[.,]\d+)*{_POW})*+"        # possessive, as citecheck's list rule
_UNIT = rf"[\s-]*(?P<unit>{_ALT})(?![A-Za-zμΩ])"
# the optional backslash: a stored JSON answer writes "A\/W"
# the second factor: "/cm", "per cm", "/cm^2" · "cm^-1", "cm-2" · "V·cm", and "V cm" / "V-cm" for a length only
_SECOND = (rf"(?:\s*(?:\\?/|\bper\b)\s*(?P<per>{_ALT})(?![A-Za-z])(?:\s?\^?\s?(?P<perpow>[23])(?!\d|\.\d))?"
           rf"|(?:\s*[·⋅∙]\s*|\.|\s*)(?P<inv>{_ALT})\s*\^?\s*\{{?[-−]\s*(?P<invpow>[123])(?!\d)"
           rf"|(?:\s*[·⋅∙*]\s*(?P<prod>{_ALT})|[.-](?P<tight>cm|mm|[μu]m))(?![A-Za-z]|[-‐](?i:waves?)(?![A-Za-z]))"
           rf"|\s(?P<len>cm|mm|[μu]m)(?![A-Za-z]|[-‐][A-Za-z]|\s+(?i:waves?)(?![A-Za-z])))?")               # "28 GHz mm-wave" is no product
PAIR_RE = re.compile(rf"(?<![\w.])(?P<num>{NUM})(?P<pow>{_POW})(?P<list>{_LIST}){_UNIT}{_SECOND}")
_TEX_DOT = re.compile(r"\$\s*(?:\\cdot|\.)\s*\$|\s*\\cdot(?![A-Za-z])\s*")      # abstracts print "V$\cdot$cm" and "V$.$cm"
_PLAIN_RE = re.compile(rf"(?<![\w.])(?P<num>{NUM})")


def _value(tok: str) -> float | None:
    t = tok.replace(" ", "").replace("−", "-")
    if THOUSANDS.fullmatch(t):
        t = t.replace(",", "")
    try:
        return float(t.replace(",", "."))
    except ValueError:
        return None


Unit = tuple[str, tuple[str, int] | None]       # ("dB", ("cm", -1)) = dB/cm, ("V", ("cm", 1)) = V·cm, ("nm", None)


def pairs(text: str) -> list[tuple[float, Unit]]:
    """[(value, unit)] for every number that carries a unit of the closed vocabulary, with its second factor if one is
    written. The members of a range or list all get its unit."""
    src = for_numbers(text).replace("µ", "μ")
    src = _TEX_DOT.sub("·", src)
    out: list[tuple[float, Unit]] = []
    pos = 0
    while True:
        m = _PLAIN_RE.search(src, pos)
        if not m:
            return out
        pos = m.end()
        p = PAIR_RE.match(src, m.start())
        if not p or p.group("pow").strip():       # a power of ten: the mantissa alone is not the value
            continue
        v = _value(p.group("num"))
        if v is None:
            continue
        g = p.groupdict()
        base = g["per"] or g["inv"] or g["prod"] or g["tight"] or g["len"]
        power = -int(g["perpow"] or 1) if g["per"] else -int(g["invpow"]) if g["inv"] else 1
        out.append((v, (_CANON[g["unit"]], (_CANON[base], power) if base else None)))


def shown(u: Unit) -> str:
    if not u[1]:
        return u[0]
    base, power = u[1]
    return u[0] + ("/" if power < 0 else "·") + base + (f"^{abs(power)}" if abs(power) > 1 else "")


def _dims(u: Unit) -> tuple:
    return DIM[u[0]], (DIM[u[1][0]], u[1][1]) if u[1] else None


def _size(u: Unit) -> float:
    return SIZE[u[0]] * (SIZE[u[1][0]] ** u[1][1] if u[1] else 1)


def _same_quantity(a: Unit, b: Unit) -> bool:
    """Equal numbers in these two units are equal quantities. K / degC and dB / dBm have one size and are not one unit."""
    twins = a[0] != b[0] and SIZE[a[0]] == SIZE[b[0]]
    return a == b or (_dims(a) == _dims(b) and math.isclose(_size(a), _size(b), rel_tol=1e-3) and not twins)


def _innocent(mine: Unit, theirs: Unit) -> bool:
    """The difference has a reading that is no error: a swapped glyph, or a second factor written on one side only."""
    bases = frozenset(u[1][0] for u in (mine, theirs) if u[1])
    return frozenset((mine[0], theirs[0])) in CONFUSABLE or bases in CONFUSABLE or bool(mine[1]) != bool(theirs[1])


def unit_mismatch(claim: str, source: str, elsewhere: str = "") -> list[tuple[str, str, str]]:
    """[(grade, claim side, source side)] — grade is "conflict" or "weak" (module docstring).
    A claim number the source does not carry, or carries with no readable unit, is not listed.
    `elsewhere` = the rest of the text `source` was cut from: a pair found there is a second quantity."""
    seen: dict[float, set[Unit]] = {}
    for v, u in pairs(source):
        seen.setdefault(abs(v), set()).add(u)
    mine = [(abs(v), u) for v, u in pairs(claim)]
    rest = {(abs(v), u) for v, u in pairs(elsewhere)}
    out = []
    for v, u in dict.fromkeys(mine):
        have = seen.get(v, set())
        if any(_same_quantity(u, h) for h in have):
            continue
        # another dimension is another quantity that shares the number: not ruled on
        have = {h for h in have if frozenset((u[0], h[0])) in CONFUSABLE
                or (DIM[h[0]] == DIM[u[0]] and (not u[1] or not h[1] or _dims(u) == _dims(h)))}
        if have:
            weak = (v, u) in rest or any((v, h) in mine or _innocent(u, h) for h in have)
            out.append(("weak" if weak else "conflict", f"{v:g} {shown(u)}", " | ".join(sorted(f"{v:g} {shown(h)}" for h in have))))
    return out


# (label, claim, source, expected grade or None) — both directions, and the silent class
CASES = [
    ("must-FIRE: nm against um", "The film is 200 nm thick.", "a film thickness of 200 um was used", "conflict"),
    ("must-FIRE: GHz against MHz", "The bandwidth is 458 GHz.", "RC limited bandwidth of our device is 458 MHz", "conflict"),
    ("must-FIRE: meV against eV", "A gap of 0.3 meV opens.", "a bulk gap of 0.3 eV", "conflict"),
    ("must-FIRE: a list member takes the list's unit", "The 5 nm film.", "films of 5, 10 or 15 um", "conflict"),
    ("must-FIRE: hyphenated unit", "The 500 nm layer.", "a 500-um-thick layer", "conflict"),
    ("must-FIRE: V against mV", "A bias of 5 V.", "a bias of 5 mV was applied", "conflict"),
    ("must-FIRE: s against ms", "A dwell of 5 s.", "with a 5 ms dwell time", "conflict"),
    ("must-FIRE: per cm against per m", "A loss of 0.5 dB/cm.", "a propagation loss of 0.5 dB/m", "conflict"),
    ("must-FIRE: per square cm against per square mm", "At 5 W/cm^2.", "at 5 W/mm²", "conflict"),
    ("must-FIRE: V·mm against V·cm", "VπL is 0.8 V·mm.", "a VπL of 0.8 V·cm", "conflict"),
    ("must-FIRE: V mm against V-cm", "VπL is 0.8 V mm.", "a VπL of 0.8 V-cm", "conflict"),
    ("must-FIRE: V·mm against a LaTeX V·cm (arXiv abstracts print it so)", "VπL is 0.8 V·mm.", r"a VπL of 0.8 V$\cdot$cm", "conflict"),
    ("must-FIRE: V·mm against V$.$cm", "VπL is 0.8 V·mm.", "a VπL of 0.8 V$.$cm", "conflict"),
    ("must-PASS: V·cm in LaTeX and with a full stop", "VπL is 0.8 V·cm and 0.9 V·cm.", r"a VπL of 0.8 V \cdot cm and 0.9 V.cm", None),
    ("must-FIRE: a compound word is no second unit", "A 28 MHz band.", "the 28 GHz mm-wave band", "conflict"),
    ("must-PASS: a compound word is no second unit", "At 28 GHz and 5 V.", "the 28 GHz mm-wave band, 5 V cm-long lines", None),
    ("must-PASS: an explicit product stays one before a hyphen", "VπL is 0.8 V·cm and 0.9 V·cm.", "a 0.8 V·cm-class, 0.9 V-cm-scale modulator", None),
    ("must-FIRE: an explicit product stays one before a hyphen", "VπL is 0.8 V·mm.", "a 0.8 V·cm-class modulator", "conflict"),
    ("must-FIRE: mm-wave is no second unit behind a hyphen either", "A 28 MHz band.", "the 28-GHz-mm-wave band", "conflict"),
    ("must-FIRE: nor is it without any hyphen", "A 28 MHz band.", "the 28 GHz mm wave band", "conflict"),
    ("must-FIRE: nor with a capital letter", "A 28 MHz band.", "the 28 GHz mm Wave band", "conflict"),
    ("must-FIRE: nor with a registry's own hyphen", "A 28 MHz band.", "the 28 GHz mm\u2010wave band", "conflict"),
    ("must-FIRE: a unit behind a stored JSON escape", "A 5 nm gap.", "a 5 \\u03bcm gap", "conflict"),
    ("must-PASS: a decimal comma is no thousand", "A 0.697 mm pin.", "a pin of 0,697 mm", None),
    ("must-FIRE: nor does it hide the unit", "A 0.697 um pin.", "a pin of 0,697 cm", "conflict"),
    ("must-PASS: +/- is one sign", "+/-500 nm", "\u00b1500 nm", None),
    ("must-FIRE: nor with both", "A 28 MHz band.", "the 28-GHz-mm-Wave band", "conflict"),
    ("must-PASS: a waveguide is not a wave", "VπL is 0.8 V·cm.", "a 0.8 V·cm-waveguide modulator", None),
    ("must-PASS: a full stop ends the sentence", "A film of 5 nm.", "The film is 5 nm. A-1 is the next sample.", None),
    ("must-FIRE: a negative power is a denominator", "At 5 mA/cm^2.", "at 5 mA mm⁻²", "conflict"),
    ("must-FIRE: MW against mW", "A 5 MW source.", "a 5 mW source", "conflict"),
    ("must-PASS: per cm^2 is cm^-2", "At 5 mA/cm^2.", "at 5 mA cm⁻²", None),
    ("must-PASS: V·cm in other words", "VπL is 0.8 V·cm.", "a VπL of 0.8 V cm", None),
    ("must-PASS: a ring operator is a degree sign (real row, 2026-12-22)", "Best at 300 C.", "best at 300 ◦C, not at 300 K", None),
    ("must-PASS: an ordinal sign is a degree sign", "Best at 300 C.", "best at 300º C, not at 300 K", None),
    ("must-PASS: the same ratio in other units", "A responsivity of 0.8 A/W.", "a responsivity of 0.8 mA/mW", None),
    ("must-PASS: the same field", "A field of 5 V/m.", "a field of 5 mV/mm", None),
    ("must-PASS: per kelvin and per degree are one", "A shift of 0.08 nm/K.", "shifts by 0.08 nm/°C", None),
    ("must-PASS: the same intensity in other units", "At 10 mW/mm2.", "at 10 kW/m²", None),
    ("must-PASS: a ratio to another quantity is another quantity", "A gradient of 5 V/m.", "a sweep of 5 mV/s", None),
    ("weak: a temperature step", "Tuned by 10 K.", "after a 10 °C rise", "weak"),
    ("weak: two quantities share the number, the claim names both", "A 10 nm oxide on 10 um wide devices.",
     "the devices were 10 μm wide", "weak"),
    ("weak: a ratio against a level", "An extinction of 3 dB.", "at 3 dBm of drive power", "weak"),
    ("must-PASS: micro sign, mu and um are one unit", "L is 200 um.", "a length of 200 µm at 780 nm", None),
    ("must-PASS: same number elsewhere with the right unit", "The pitch is 250 um.", "250 channels, pitch 250 μm, 250 nm oxide", None),
    ("must-PASS: range member", "Annealed at 180 C.", "annealed between 180-350 °C", None),
    ("must-PASS: spelled-out unit", "5 microns of oxide.", "an oxide of 5 μm", None),
    ("must-PASS: percent word", "12 percent MR.", "the film has ~12% MR", None),
    ("weak: a lost mu is a text-layer fault as often as a wrong claim", "A gap of 5 um.", "a gap of 5 mm", "weak"),
    ("weak: OCR reads mu as p (real row, 2026-12-22)", "A tolerance of 5.0 um.",
     "the excess coupling loss is kept within 1 dB within 5.0 pm alignment window", "weak"),
    ("must-PASS: a JSON-escaped slash is a slash", "A responsivity of 0.5 A/W.", "efficiency of 0.5 A\\/W and 0.45", None),
    ("weak: Omega read as W", "A 50 ohm load.", "a 50 W load", "weak"),
    ("weak: per-length dropped", "An extinction ratio of 1.43 dB.", "an extinction ratio of 1.43 dB/μm", "weak"),
    ("must-PASS: another quantity shares the number (table header holds the unit)", "A width of 1.55 um.",
     "the loss is 1.55 dB at the facet", None),
    ("undetermined (silent): the source number has no unit", "30 nm oxide.", "a value of 30 was used", None),
    ("undetermined (silent): the unit is not in the vocabulary", "3 QL films.", "3 nm films", None),
    ("undetermined (silent): the number is absent (numeric check's job)", "7 nm.", "9 um", None),
    ("undetermined (silent): a mantissa is not the value", "1.2 cm.", "1.2 × 10^19 cm^-3", None),
]


def selfcheck() -> list[str]:
    bad = [f"{u}: no dimension" for u in UNITS if u not in DIM]
    bad += [f"{u}: in two dimensions" for u in DIM if sum(u in d for d in _DIMENSIONS) != 1]
    for label, claim, source, want in CASES:
        got = unit_mismatch(claim, source)
        grade = got[0][0] if got else None
        if grade != want:
            bad.append(f"{label}: got {got or None}, want {want}")
    for elsewhere, want in (("the oxide is 10 nm thick", "weak"), ("the oxide is 12 nm thick", "conflict")):
        got = unit_mismatch("A 10 nm oxide.", "devices 10 um wide", elsewhere)
        if [g[0] for g in got] != [want]:
            bad.append(f"the claim's pair in the rest of the text ({elsewhere}): got {got}, want {want}")
    return bad


if __name__ == "__main__":
    problems = selfcheck()
    print("\n".join(problems) or f"unitnorm: {len(CASES) + 2} cases behave")
    raise SystemExit(1 if problems else 0)
