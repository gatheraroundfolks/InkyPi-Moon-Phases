"""Offline lunar calculations (no network, no API key).

Uses the low-precision Meeus series for the Sun's and Moon's ecliptic longitude.
Accuracy: illumination within ~1 %, phase times within roughly +/- 2 hours,
which is plenty for a wall display.
"""
import math
from datetime import datetime, timedelta, timezone

SYNODIC_MONTH = 29.530588853
UNIX_EPOCH_JD = 2440587.5

# (name, centre angle of Moon-Sun elongation in degrees)
PHASES = [
    ("New Moon", 0),
    ("Waxing Crescent", 45),
    ("First Quarter", 90),
    ("Waxing Gibbous", 135),
    ("Full Moon", 180),
    ("Waning Gibbous", 225),
    ("Third Quarter", 270),
    ("Waning Crescent", 315),
]


def to_jd(dt):
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp() / 86400.0 + UNIX_EPOCH_JD


def from_jd(jd):
    return datetime.fromtimestamp((jd - UNIX_EPOCH_JD) * 86400.0, tz=timezone.utc)


def _sin(x):
    return math.sin(math.radians(x))


def elongation(jd):
    """Moon-Sun ecliptic longitude difference, 0..360 (0 = new, 180 = full)."""
    t = (jd - 2451545.0) / 36525.0
    # Sun
    l0 = 280.46646 + 36000.76983 * t
    m_sun = 357.52911 + 35999.05029 * t
    c = ((1.914602 - 0.004817 * t) * _sin(m_sun)
         + 0.019993 * _sin(2 * m_sun) + 0.000289 * _sin(3 * m_sun))
    sun_lon = l0 + c
    # Moon
    lm = 218.3164477 + 481267.88123421 * t
    d = 297.8501921 + 445267.1114034 * t
    m = 357.5291092 + 35999.0502909 * t
    mp = 134.9633964 + 477198.8675055 * t
    f = 93.2720950 + 483202.0175233 * t
    moon_lon = (lm
                + 6.288774 * _sin(mp)
                + 1.274027 * _sin(2 * d - mp)
                + 0.658314 * _sin(2 * d)
                + 0.213618 * _sin(2 * mp)
                - 0.185116 * _sin(m)
                - 0.114332 * _sin(2 * f)
                + 0.058793 * _sin(2 * d - 2 * mp)
                + 0.057066 * _sin(2 * d - m - mp)
                + 0.053322 * _sin(2 * d + mp)
                + 0.045758 * _sin(2 * d - m))
    return (moon_lon - sun_lon) % 360.0


def illumination(jd):
    """Fraction of the disc that is lit, 0..1."""
    return (1 - math.cos(math.radians(elongation(jd)))) / 2


def phase_index(elong):
    """Index into PHASES for the 45-degree wide phase containing `elong`."""
    return int(((elong + 22.5) % 360) // 45)


def _diff(jd, target):
    return ((elongation(jd) - target + 180.0) % 360.0) - 180.0


def find_crossing(jd_start, target, direction=1):
    """Time at which elongation passes `target` degrees, searching forward
    (direction=1) or backward (direction=-1) from jd_start."""
    step = 0.25 * direction
    a = jd_start
    fa = _diff(a, target)
    for _ in range(int(40 / 0.25)):  # a bit more than one lunation
        b = a + step
        fb = _diff(b, target)
        lo, hi = (a, b) if direction == 1 else (b, a)
        f_lo, f_hi = (fa, fb) if direction == 1 else (fb, fa)
        if f_lo < 0 <= f_hi and abs(f_hi - f_lo) < 90:
            for _ in range(40):
                mid = (lo + hi) / 2
                if _diff(mid, target) < 0:
                    lo = mid
                else:
                    hi = mid
            return (lo + hi) / 2
        a, fa = b, fb
    return None


def next_event(jd, target):
    return find_crossing(jd, target, 1)


def previous_event(jd, target):
    return find_crossing(jd, target, -1)


def moon_state(now_utc):
    """Everything the plugin needs about 'now'."""
    jd = to_jd(now_utc)
    e = elongation(jd)
    idx = phase_index(e)
    last_new = previous_event(jd, 0)
    age = jd - last_new if last_new else e / 360.0 * SYNODIC_MONTH
    return {
        "jd": jd,
        "elongation": e,
        "illumination": illumination(jd),
        "age": age,
        "phase_index": idx,
        "phase_name": PHASES[idx][0],
    }


def lunar_strip(now_utc):
    """Seven phase columns centred on the current phase.

    Returns a list of dicts: {"name", "elongation", "when" (aware UTC datetime), "today"}
    Offsets -3..-1 are the centres of the previous phases, +1..+3 the next ones.
    """
    jd = to_jd(now_utc)
    cur = phase_index(elongation(jd))
    strip = []
    for k in range(-3, 4):
        idx = (cur + k) % 8
        name, centre = PHASES[idx]
        if k == 0:
            when = from_jd(jd)
            elong = elongation(jd)
        else:
            t = find_crossing(jd, centre, 1 if k > 0 else -1)
            when = from_jd(t) if t else from_jd(jd + k * 3.69)
            elong = float(centre)
        strip.append({"name": name, "elongation": elong, "when": when, "today": k == 0})
    return strip


def next_primary_phases(now_utc):
    """Next New / First Quarter / Full / Third Quarter moments (UTC)."""
    jd = to_jd(now_utc)
    out = {}
    for name, angle in (("New Moon", 0), ("First Quarter", 90),
                        ("Full Moon", 180), ("Third Quarter", 270)):
        t = next_event(jd, angle)
        out[name] = from_jd(t) if t else None
    return out


def moon_svg(elong, size=100, hemisphere="north"):
    """Inline SVG of the moon disc: dark side black, lit side white, outlined."""
    r = size / 2 - 3
    cx = cy = size / 2
    e = elong % 360
    c = math.cos(math.radians(e))
    rx = abs(c) * r
    waxing = e < 180
    # Lit part drawn for a waxing moon (lit limb on the right), mirrored if waning
    if e < 1 or e > 359:
        lit = ""
    else:
        # crescent (e<90): terminator bulges right -> sweep 0 ; gibbous: bulges left -> sweep 1
        eff = e if waxing else 360 - e
        sweep = 0 if eff < 90 else 1
        lit = (f'<path d="M {cx:.2f} {cy - r:.2f} '
               f'A {r:.2f} {r:.2f} 0 0 1 {cx:.2f} {cy + r:.2f} '
               f'A {max(rx, 0.01):.2f} {r:.2f} 0 0 {sweep} {cx:.2f} {cy - r:.2f} Z" '
               f'fill="#fff"')
        flip = (not waxing) if hemisphere == "north" else waxing
        if flip:
            lit += f' transform="translate({size} 0) scale(-1 1)"'
        lit += "/>"
    return (f'<svg viewBox="0 0 {size} {size}" xmlns="http://www.w3.org/2000/svg">'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#000"/>{lit}'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#000" stroke-width="3"/></svg>')
