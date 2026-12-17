"""
Keep the shading in snow when the day/night tint flattens it.

Snow gets its depth from small differences: shadowed drifts a little bluer and darker than the
lit snow. From late afternoon on, the hour's tint pulls every colour toward grey (--desat), so
those differences shrink until the snow reads as flat patches of one colour. Grass, sand and
rock have far more variation to start with, so on them the same loss doesn't show.

restore() works on palettes only. For the snow-like entries (light, low chroma at noon) it
measures, in Lab, how far each sits from the snow average at noon and at this hour, and moves
the hour's spread back toward noon's by the share of it the hour lost. The averages and that
share come from all of the hour's sheets together (Reference), so a colour maps the same way in
every sheet. The hour's average colour is kept, so the light's colour doesn't change; hours
that lost nothing (noon, and 17:00, whose glow already splits lit and shadowed snow) are left
as they are. No colour ends up brighter than at noon.
"""
from typing import Iterable, List

import numpy as np

_M_TO_XYZ = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
_M_TO_RGB = np.array([[3.2406, -1.5372, -0.4986], [-0.9689, 1.8758, 0.0415], [0.0557, -0.2040, 1.0570]])
_WHITE = np.array([0.95047, 1.0, 1.08883])
_LUMA = np.array([0.2126, 0.7152, 0.0722])


def _lab(rgb: np.ndarray) -> np.ndarray:
    c = rgb / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    xyz = np.einsum("ij,nj->ni", _M_TO_XYZ, c) / _WHITE
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[:, 1] - 16, 500 * (f[:, 0] - f[:, 1]), 200 * (f[:, 1] - f[:, 2])], -1)


def _rgb(lab: np.ndarray) -> np.ndarray:
    fy = (lab[:, 0] + 16) / 116
    f = np.stack([fy + lab[:, 1] / 500, fy, fy - lab[:, 2] / 200], -1)
    xyz = np.where(f ** 3 > 0.008856, f ** 3, (f - 16 / 116) / 7.787) * _WHITE
    c = np.einsum("ij,nj->ni", _M_TO_RGB, xyz)
    c = np.where(c > 0.0031308, 1.055 * np.clip(c, 0, None) ** (1 / 2.4) - 0.055, 12.92 * c)
    return np.clip(np.round(c * 255), 0, 255)


def _smooth(x: np.ndarray, a: float, b: float) -> np.ndarray:
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def snow_weight(lab: np.ndarray) -> np.ndarray:
    """How snow-like each colour is at noon: light and nearly grey, 0..1."""
    return _smooth(lab[:, 0], 70, 85) * (1 - _smooth(np.hypot(lab[:, 1], lab[:, 2]), 12, 24))


class Reference:
    """
    One hour's snow statistics, shared by every sheet so that a colour maps the same way in all
    of them (per-sheet statistics left seams where tiles from different sheets meet). Built from
    (noon palette, hour palette, pixel counts) of every sheet in the hour.
    """

    def __init__(self, sheets):
        l0, l1, w = [], [], []
        for noon_pal, hour_pal, counts in sheets:
            a = _lab(np.array(noon_pal[:762], float).reshape(254, 3))
            l0.append(a)
            l1.append(_lab(np.array(hour_pal[:762], float).reshape(254, 3)))
            w.append(np.array(list(counts)[:254], float) * snow_weight(a))
        L0, L1, W = np.concatenate(l0), np.concatenate(l1), np.concatenate(w)
        self.ok = W.sum() > 0
        if not self.ok:
            return
        self.m0 = (L0 * W[:, None]).sum(0) / W.sum()
        self.m1 = (L1 * W[:, None]).sum(0) / W.sum()
        d, e = L0 - self.m0, L1 - self.m1
        sd = lambda v, ch: np.sqrt((W * v[:, ch] ** 2).sum() / W.sum())
        self.noon_ab, self.noon_l = sd(d, 1) + sd(d, 2), sd(d, 0)
        self.hour_ab, self.hour_l = sd(e, 1) + sd(e, 2), sd(e, 0)

    def lost(self, gain: float):
        """The share of noon's spread (times gain) that this hour lost: (hue, lightness)."""
        if not self.ok:
            return 0.0, 0.0
        ab = np.clip(1 - self.hour_ab / (gain * self.noon_ab), 0, 1) if self.noon_ab > 0.5 else 0.0
        l = np.clip(1 - self.hour_l / (gain * self.noon_l), 0, 1) if self.noon_l > 0.5 else 0.0
        return float(ab), float(l)


def restore(noon_pal: List[int], hour_pal: List[int], ref: "Reference", strength: float,
            gain: float = 1.0, skip: Iterable[int] = ()) -> List[int]:
    """
    noon_pal, hour_pal: 768-long palettes of one sheet at 1200 and at this hour. ref: the
    hour's Reference. strength 0..1: how much of the lost spread comes back. gain: the spread to
    aim for, as a share of noon's. skip: indices to leave alone. Returns a new hour palette.
    """
    lost_ab, lost_l = ref.lost(gain)
    if strength <= 0 or (lost_ab == 0 and lost_l == 0):
        return list(hour_pal)
    p0 = np.array(noon_pal[:768], float).reshape(256, 3)
    p1 = np.array(hour_pal[:768], float).reshape(256, 3)
    L0, L1 = _lab(p0), _lab(p1)
    snow = snow_weight(L0)
    snow[list(skip)] = 0
    d, e = L0 - ref.m0, L1 - ref.m1
    k = strength * snow
    t = e.copy()
    t[:, 0] += k * lost_l * (gain * d[:, 0] - e[:, 0])
    t[:, 1:] += (k * lost_ab)[:, None] * (gain * d[:, 1:] - e[:, 1:])
    new = _rgb(ref.m1 + t)
    y_new, y_noon = new @ _LUMA, p0 @ _LUMA
    over = y_new > y_noon
    new[over] = np.floor(new[over] * (y_noon[over] / y_new[over])[:, None])
    out = list(hour_pal)
    for i in np.nonzero(snow > 0)[0]:
        out[3 * i: 3 * i + 3] = [int(v) for v in new[i]]
    return out
