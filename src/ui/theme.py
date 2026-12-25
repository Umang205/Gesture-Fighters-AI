"""Visual theme palette, font helpers, and UI drawing primitives."""

from dataclasses import dataclass

import pygame


@dataclass(frozen=True)
class ThemeColors:
    bg_dark: tuple[int, int, int] = (11, 14, 24)
    panel_bg: tuple[int, int, int] = (18, 23, 38)
    panel_border: tuple[int, int, int] = (64, 86, 130)
    text_primary: tuple[int, int, int] = (242, 246, 255)
    text_secondary: tuple[int, int, int] = (156, 174, 208)
    accent_cyan: tuple[int, int, int] = (56, 218, 255)
    accent_gold: tuple[int, int, int] = (255, 208, 84)
    accent_crimson: tuple[int, int, int] = (255, 76, 94)
    accent_violet: tuple[int, int, int] = (186, 108, 255)
    accent_green: tuple[int, int, int] = (86, 240, 155)
    hp_green: tuple[int, int, int] = (62, 224, 136)
    hp_yellow: tuple[int, int, int] = (255, 204, 62)
    hp_red: tuple[int, int, int] = (255, 68, 84)
    hp_drain: tuple[int, int, int] = (255, 255, 255)


COLORS = ThemeColors()


class FontBank:
    """Lazy-cached font loader with clean cross-platform fallbacks."""

    def __init__(self) -> None:
        self._cache: dict[tuple[int, bool], pygame.font.Font] = {}
        self._candidates = [
            "bahnschrift",
            "segoeui",
            "dejavusans",
            "arial",
        ]

    def get(self, size: int, bold: bool = False) -> pygame.font.Font:
        key = (size, bold)
        if key not in self._cache:
            font = pygame.font.SysFont(self._candidates, size, bold=bold)
            self._cache[key] = font
        return self._cache[key]


def draw_panel(
    surface: pygame.Surface,
    rect: pygame.Rect,
    fill: tuple[int, int, int] = COLORS.panel_bg,
    border: tuple[int, int, int] = COLORS.panel_border,
    alpha: int = 215,
    radius: int = 12,
    border_width: int = 2,
) -> None:
    """Draw a semi-transparent rounded UI panel."""
    panel = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(panel, (*fill, alpha), panel.get_rect(), border_radius=radius)
    if border_width > 0:
        pygame.draw.rect(
            panel,
            (*border, min(255, alpha + 30)),
            panel.get_rect(),
            width=border_width,
            border_radius=radius,
        )
    surface.blit(panel, rect.topleft)


def draw_glow_circle(
    surface: pygame.Surface,
    center: tuple[float, float],
    radius: float,
    color: tuple[int, int, int],
    alpha: int = 110,
) -> None:
    """Draw a soft additive-style radial glow circle."""
    r = max(2, int(radius))
    glow = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
    pygame.draw.circle(glow, (*color, alpha), (r, r), r)
    pygame.draw.circle(glow, (*color, min(255, alpha + 60)), (r, r), max(1, int(r * 0.55)))
    surface.blit(glow, (int(center[0]) - r, int(center[1]) - r))


def draw_text_centered(
    surface: pygame.Surface,
    font: pygame.font.Font,
    text: str,
    color: tuple[int, int, int],
    center: tuple[int, int],
    shadow: bool = True,
) -> pygame.Rect:
    """Render text centered at `center` with an optional crisp drop shadow."""
    if shadow:
        sh = font.render(text, True, (0, 0, 0))
        sh_rect = sh.get_rect(center=(center[0] + 2, center[1] + 2))
        surface.blit(sh, sh_rect)
    rendered = font.render(text, True, color)
    rect = rendered.get_rect(center=center)
    surface.blit(rendered, rect)
    return rect
