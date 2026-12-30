"""Generate a looping indexed texture directly in page coordinates."""

from math import sin, cos, tau
from functools import lru_cache

FRAMES = 72
COLORS = [
    (7, 4, 15),
    (28, 15, 61),
    (77, 35, 149),
    (136, 79, 236),
    (184, 144, 255),
    (237, 222, 255),
]


@lru_cache
def palette():
    result = bytearray()
    for i in range(32):
        level = i * (len(COLORS) - 1) / 31
        j = min(int(level), len(COLORS) - 2)
        for a, b in zip(COLORS[j], COLORS[j + 1]):
            result.append(round(a + (b - a) * (level - j)))
    return bytes(result)


def field(left, top, cols, rows, viewport):
    """Move two crossing wave fronts in a circle through a warped grid.

    Each SVG has its own playback clock. Ease displacement to zero on cuts
    so neighboring images meet even if one is paused or loads late.
    """
    cells = []
    for y in range(rows):
        v = (top + y) / 12
        for x in range(cols):
            u = (left + x - viewport / 12) / 12
            edge = min(y, rows - y - 1)
            if left > 0:
                edge = min(edge, x)
            if (left + cols) * 6 < viewport:
                edge = min(edge, cols - x - 1)
            t = min(1, edge / max(2, min(10, rows // 2, cols // 2)))
            motion = t * t * (3 - 2 * t)
            bend = v + 0.9 * cos(0.72 * u - 0.61 * v)
            phase = (
                1.32 * bend
                + 0.74 * u
                + 1.3 * sin(0.7 * u + 0.53 * v)
                + 0.38 * cos(1.7 * u - v)
            )
            angle = 0.68 * u - 0.46 * v + 0.6 * cos(u)
            glow = 0.86 + 0.26 * sin(0.56 * u + 0.76 * v)
            cells.append((phase, motion * cos(angle), motion * sin(angle), glow))

    # A soft shoulder around each ridge, plus a thin second band of light.
    ramp = []
    for i in range(512):
        a = tau * i / 512
        light = (0.5 + 0.5 * cos(a)) ** 3 + 0.27 * (0.5 + 0.5 * cos(a * 2 - 2.1)) ** 7
        ramp.append(29 * light)
    for frame in range(FRAMES):
        angle = tau * frame / FRAMES
        dx, dy = cos(angle) * 1.35, sin(angle) * 1.35
        yield bytes(
            min(31, int(g * ramp[int((p + dx * a + dy * b) * 512 / tau) & 511]))
            for p, a, b, g in cells
        )
