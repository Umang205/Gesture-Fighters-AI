"""Pygame renderer for Gesture Fighters AI arenas, fighters, HUD, and menus."""

import math
import random
from typing import Optional

import numpy as np
import pygame

from src.game.config import (
    ArenaConfig,
    Difficulty,
    FIGHTER_ROSTER,
    FighterProfile,
    GameMode,
    MOVES,
    MatchPhase,
    StageId,
)
from src.game.engine import GameEngine
from src.game.fighter import Fighter, FighterState, Projectile
from src.ui.theme import COLORS, FontBank, draw_glow_circle, draw_panel, draw_text_centered
from src.vision.models import GESTURE_LABELS, GestureDetection, GestureType


def _lerp_color(
    a: tuple[int, int, int],
    b: tuple[int, int, int],
    t: float,
) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(a[0] + (b[0] - a[0]) * t),
        int(a[1] + (b[1] - a[1]) * t),
        int(a[2] + (b[2] - a[2]) * t),
    )


class GameRenderer:
    """Renders all game screens, animated arenas, articulated fighters, and HUD."""

    def __init__(self, arena: Optional[ArenaConfig] = None) -> None:
        self.arena = arena or ArenaConfig()
        self.fonts = FontBank()
        self._time: float = 0.0
        self._bg_cache: dict[StageId, pygame.Surface] = {}
        self._rain = [
            [random.uniform(0, self.arena.width), random.uniform(0, self.arena.height), random.uniform(520, 820)]
            for _ in range(75)
        ]
        self._petals = [
            [
                random.uniform(0, self.arena.width),
                random.uniform(0, self.arena.height),
                random.uniform(28, 60),
                random.uniform(0, math.tau),
                random.uniform(3.5, 6.5),
            ]
            for _ in range(42)
        ]

    def tick(self, dt: float) -> None:
        self._time += dt
        w, h = self.arena.width, self.arena.height
        for drop in self._rain:
            drop[0] -= drop[2] * 0.14 * dt
            drop[1] += drop[2] * dt
            if drop[1] > h:
                drop[1] = -20.0
                drop[0] = random.uniform(0, w + 160)
        for petal in self._petals:
            petal[0] -= petal[2] * 0.85 * dt + math.sin(self._time * 2.0 + petal[3]) * 18.0 * dt
            petal[1] += petal[2] * 0.55 * dt
            if petal[1] > self.arena.floor_y + 12 or petal[0] < -20:
                petal[0] = random.uniform(0, w + 140)
                petal[1] = random.uniform(-40, 200)

    def _get_stage_surface(self, stage: StageId) -> pygame.Surface:
        if stage in self._bg_cache:
            return self._bg_cache[stage]

        w, h = self.arena.width, self.arena.height
        floor_y = self.arena.floor_y
        surf = pygame.Surface((w, h))

        if stage == StageId.NEO_TOKYO:
            top = (14, 16, 44)
            mid = (52, 24, 78)
            bot = (138, 46, 98)
            for y in range(floor_y):
                t = y / max(1, floor_y)
                c = _lerp_color(top, mid, t * 1.6) if t < 0.62 else _lerp_color(mid, bot, (t - 0.62) / 0.38)
                pygame.draw.line(surf, c, (0, y), (w, y))

            # Glowing cyber moon/sun
            draw_glow_circle(surf, (w * 0.5, floor_y * 0.48), 165, (255, 86, 150), alpha=45)
            pygame.draw.circle(surf, (255, 165, 185), (w // 2, int(floor_y * 0.48)), 78)
            for stripe_y in range(int(floor_y * 0.48) + 8, int(floor_y * 0.48) + 78, 12):
                pygame.draw.line(surf, mid, (w // 2 - 80, stripe_y), (w // 2 + 80, stripe_y), 4)

            # Parallax skyline silhouettes
            rng = random.Random(101)
            x = 0
            while x < w:
                bw = rng.randint(52, 118)
                bh = rng.randint(150, 340)
                by = floor_y - bh
                pygame.draw.rect(surf, (18, 22, 46), (x, by, bw, bh))
                pygame.draw.rect(surf, (38, 52, 92), (x, by, bw, bh), 1)
                win_color = rng.choice([(70, 225, 255), (255, 92, 175), (255, 220, 120)])
                for wy in range(by + 16, floor_y - 24, 18):
                    for wx in range(x + 10, x + bw - 14, 16):
                        if rng.random() > 0.42:
                            pygame.draw.rect(surf, win_color, (wx, wy, 7, 9))
                x += bw - 6

            # Rooftop battle floor with neon grid
            pygame.draw.rect(surf, (16, 20, 34), (0, floor_y, w, h - floor_y))
            pygame.draw.line(surf, (56, 228, 255), (0, floor_y), (w, floor_y), 3)
            for gy in range(floor_y + 18, h, 26):
                pygame.draw.line(surf, (34, 62, 96), (0, gy), (w, gy), 1)
            for gx in range(-200, w + 260, 96):
                pygame.draw.line(surf, (36, 70, 108), (gx, floor_y), (gx + (gx - w * 0.5) * 0.65, h), 1)
            pygame.draw.line(surf, (255, 86, 170), (140, floor_y + 8), (w - 140, floor_y + 8), 2)
        else:
            # CRIMSON_DOJO
            top = (28, 18, 42)
            mid = (140, 48, 56)
            bot = (242, 148, 76)
            for y in range(floor_y):
                t = y / max(1, floor_y)
                c = _lerp_color(top, mid, t * 1.65) if t < 0.6 else _lerp_color(mid, bot, (t - 0.6) / 0.4)
                pygame.draw.line(surf, c, (0, y), (w, y))

            # Rising sun
            draw_glow_circle(surf, (w * 0.5, floor_y * 0.56), 175, (255, 196, 100), alpha=55)
            pygame.draw.circle(surf, (255, 222, 145), (w // 2, int(floor_y * 0.56)), 92)

            # Distant mountain ridges
            m1 = [(0, floor_y), (180, floor_y - 190), (420, floor_y - 95), (680, floor_y - 230),
                  (960, floor_y - 110), (1160, floor_y - 210), (w, floor_y - 120), (w, floor_y)]
            pygame.draw.polygon(surf, (62, 26, 38), m1)
            m2 = [(0, floor_y), (240, floor_y - 120), (560, floor_y - 50), (880, floor_y - 135),
                  (w, floor_y - 60), (w, floor_y)]
            pygame.draw.polygon(surf, (42, 18, 28), m2)

            # Iconic Torii gate silhouette center stage
            tx = w // 2
            pillar_col = (142, 28, 34)
            dark_col = (34, 14, 20)
            pygame.draw.rect(surf, pillar_col, (tx - 165, floor_y - 270, 26, 270))
            pygame.draw.rect(surf, pillar_col, (tx + 139, floor_y - 270, 26, 270))
            pygame.draw.rect(surf, pillar_col, (tx - 215, floor_y - 282, 430, 24), border_radius=4)
            pygame.draw.rect(surf, dark_col, (tx - 228, floor_y - 294, 456, 16), border_radius=6)
            pygame.draw.rect(surf, pillar_col, (tx - 195, floor_y - 218, 390, 18))
            pygame.draw.rect(surf, dark_col, (tx - 26, floor_y - 268, 52, 54))

            # Hanging lantern posts
            for lx in (190, w - 190):
                pygame.draw.rect(surf, (38, 22, 22), (lx - 6, floor_y - 190, 12, 190))
                draw_glow_circle(surf, (lx, floor_y - 180), 46, (255, 190, 80), alpha=65)
                pygame.draw.ellipse(surf, (255, 205, 108), (lx - 15, floor_y - 198, 30, 38))
                pygame.draw.ellipse(surf, (130, 36, 24), (lx - 15, floor_y - 198, 30, 38), 2)

            # Wooden dojo courtyard floor
            pygame.draw.rect(surf, (58, 36, 28), (0, floor_y, w, h - floor_y))
            pygame.draw.line(surf, (238, 174, 88), (0, floor_y), (w, floor_y), 3)
            for gy in range(floor_y + 20, h, 24):
                pygame.draw.line(surf, (42, 25, 19), (0, gy), (w, gy), 2)
            for gx in range(80, w, 120):
                pygame.draw.line(surf, (78, 48, 34), (gx, floor_y), (gx + (gx - w * 0.5) * 0.5, h), 1)

        self._bg_cache[stage] = surf
        return surf

    def draw_stage(self, surface: pygame.Surface, stage: StageId) -> None:
        surface.blit(self._get_stage_surface(stage), (0, 0))
        if stage == StageId.NEO_TOKYO:
            for drop in self._rain:
                x, y = int(drop[0]), int(drop[1])
                pygame.draw.line(surface, (140, 210, 255), (x, y), (x - 3, y + 15), 1)
        else:
            for petal in self._petals:
                px, py, size = int(petal[0]), int(petal[1]), int(petal[4])
                pygame.draw.ellipse(surface, (255, 182, 202), (px, py, size + 2, size - 1))

    def render_match(
        self,
        surface: pygame.Surface,
        engine: GameEngine,
        stage: StageId,
        camera_frame_rgb: Optional[np.ndarray] = None,
        show_camera: bool = True,
        p1_detection: Optional[GestureDetection] = None,
        p2_detection: Optional[GestureDetection] = None,
        fps: float = 0.0,
        muted: bool = False,
        paused: bool = False,
    ) -> None:
        """Render the complete active fighting frame."""
        world = pygame.Surface((self.arena.width, self.arena.height))
        self.draw_stage(world, stage)

        # Draw ground shadows under both fighters.
        for fighter in (engine.p1, engine.p2):
            height_above = max(0.0, self.arena.floor_y - fighter.y)
            scale = max(0.35, 1.0 - height_above / 320.0)
            sw = int(78 * scale)
            sh = int(16 * scale)
            shadow = pygame.Surface((sw * 2, sh * 2), pygame.SRCALPHA)
            pygame.draw.ellipse(shadow, (0, 0, 0, int(115 * scale)), (0, 0, sw * 2, sh * 2))
            world.blit(shadow, (int(fighter.x) - sw, self.arena.floor_y - sh // 2))

        # Draw fighters (attacker on top).
        order = (engine.p2, engine.p1) if engine.p1.state == FighterState.ATTACK else (engine.p1, engine.p2)
        for fighter in order:
            self._draw_fighter(world, fighter)

        # Draw projectiles and particles.
        for proj in engine.projectiles:
            self._draw_projectile(world, proj)
        self._draw_particles(world, engine)

        # Apply camera shake offset when blitting world to screen.
        sx, sy = engine.get_shake_offset()
        surface.fill((0, 0, 0))
        surface.blit(world, (int(sx), int(sy)))

        # KO flash overlay.
        if engine.ko_flash_alpha > 1.0:
            flash = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
            flash.fill((255, 245, 210, int(min(200, engine.ko_flash_alpha))))
            surface.blit(flash, (0, 0))

        self._draw_hud(surface, engine, fps=fps, muted=muted)
        self._draw_round_banners(surface, engine)

        if show_camera and camera_frame_rgb is not None:
            big_training_cam = (engine.mode == GameMode.TRAINING)
            self._draw_camera_pip(
                surface,
                camera_frame_rgb,
                p1_detection=p1_detection,
                p2_detection=p2_detection,
                large=big_training_cam,
            )

        if engine.mode == GameMode.TRAINING:
            self._draw_training_legend(surface)

        if paused:
            self._draw_pause_overlay(surface, muted=muted, show_camera=show_camera)

    def _draw_fighter(self, surface: pygame.Surface, fighter: Fighter) -> None:
        p = fighter.profile
        f = fighter.facing
        x = fighter.x
        y = fighter.y
        t = fighter.anim_time
        state = fighter.state
        flash = fighter.flash_timer > 0.0

        primary = (255, 255, 255) if flash else p.primary_color
        secondary = (230, 238, 255) if flash else p.secondary_color
        accent = (255, 255, 255) if flash else p.accent_color
        skin = (255, 255, 255) if flash else p.skin_color

        # Flowing scarf trail rendered behind the torso.
        if len(fighter.scarf_trail) >= 2:
            pts = []
            for idx, (sx, sy) in enumerate(fighter.scarf_trail):
                wave = math.sin(t * 10.0 - idx * 0.7) * (idx * 1.4)
                pts.append((sx - f * idx * 6.5, sy + wave))
            for idx in range(len(pts) - 1):
                width = max(2, 11 - idx)
                pygame.draw.line(surface, p.scarf_color, pts[idx], pts[idx + 1], width)

        if state == FighterState.KO:
            # Dramatic knocked-down pose.
            torso_a = (x - f * 48, y - 16)
            torso_b = (x + f * 18, y - 24)
            pygame.draw.line(surface, secondary, torso_a, torso_b, 26)
            pygame.draw.line(surface, primary, (x - f * 24, y - 18), torso_b, 22)
            pygame.draw.circle(surface, skin, (int(x + f * 34), int(y - 26)), 18)
            pygame.draw.line(surface, primary, (x - f * 52, y - 12), (x - f * 86, y - 8), 14)
            return

        # Idle breathe / walk bob offsets.
        bob = 0.0
        stride = 0.0
        lean = 0.0
        if state == FighterState.IDLE:
            bob = math.sin(t * 5.2) * 3.5
        elif state == FighterState.WALK:
            bob = abs(math.sin(t * 11.0)) * -5.0
            stride = math.sin(t * 11.0) * 20.0
            lean = f * 7.0
        elif state == FighterState.BLOCK:
            bob = 6.0
            lean = -f * 4.0
        elif state == FighterState.HITSTUN:
            lean = -f * 16.0
            bob = 4.0
        elif state == FighterState.VICTORY:
            bob = math.sin(t * 6.0) * 4.0

        hip_x = x + lean * 0.35
        hip_y = y - 70.0 + bob
        shoulder_x = x + lean
        shoulder_y = y - 122.0 + bob
        head_x = shoulder_x + lean * 0.25
        head_y = shoulder_y - 26.0

        # Default limb targets.
        l_foot = (x - 16 - stride, y - 6)
        r_foot = (x + 16 + stride, y - 6)
        l_hand = (shoulder_x - f * 20, shoulder_y + 22)
        r_hand = (shoulder_x + f * 26, shoulder_y + 16)
        glow_hand: Optional[tuple[float, float]] = None

        if state == FighterState.JUMP:
            l_foot = (x - 18, y - 28)
            r_foot = (x + 16, y - 16)
            l_hand = (shoulder_x - f * 26, shoulder_y - 4)
            r_hand = (shoulder_x + f * 24, shoulder_y - 10)
        elif state == FighterState.BLOCK:
            l_hand = (shoulder_x + f * 24, shoulder_y + 2)
            r_hand = (shoulder_x + f * 30, shoulder_y - 12)
        elif state == FighterState.HITSTUN:
            l_hand = (shoulder_x - f * 30, shoulder_y - 10)
            r_hand = (shoulder_x + f * 18, shoulder_y - 22)
        elif state == FighterState.VICTORY:
            l_hand = (shoulder_x - f * 24, shoulder_y + 12)
            r_hand = (shoulder_x + f * 14, shoulder_y - 54)
        elif state == FighterState.ATTACK and fighter.current_move is not None:
            mname = fighter.current_move.name
            prog = fighter.attack_progress()
            ext = math.sin(min(1.0, prog * 1.25) * math.pi)
            if mname == "PUNCH":
                lean = f * 18.0 * ext
                shoulder_x = x + lean
                head_x = shoulder_x + f * 4.0
                r_hand = (shoulder_x + f * (24 + 68 * ext), shoulder_y + 6)
                l_hand = (shoulder_x - f * 22, shoulder_y + 18)
                if ext > 0.45:
                    glow_hand = r_hand
            elif mname == "KICK":
                lean = -f * 14.0 * ext
                shoulder_x = x + lean
                head_x = shoulder_x - f * 4.0
                r_foot = (hip_x + f * (20 + 88 * ext), hip_y - 18 * ext)
                l_hand = (shoulder_x - f * 26, shoulder_y + 8)
                r_hand = (shoulder_x + f * 16, shoulder_y + 22)
                if ext > 0.45:
                    glow_hand = r_foot
            elif mname == "AIR_STRIKE":
                r_foot = (hip_x + f * (22 + 78 * ext), hip_y + 14)
                l_foot = (hip_x - f * 18, hip_y + 22)
                if ext > 0.35:
                    glow_hand = r_foot
            elif mname == "SPECIAL":
                charge = max(0.0, 1.0 - abs(prog - 0.38) * 3.0)
                l_hand = (shoulder_x + f * (10 + 48 * prog), shoulder_y + 10)
                r_hand = (shoulder_x + f * (14 + 54 * prog), shoulder_y + 18)
                if charge > 0.1:
                    draw_glow_circle(surface, r_hand, 18 + 30 * charge, p.primary_color, alpha=130)

        # Back leg & arm.
        pygame.draw.line(surface, secondary, (hip_x, hip_y), l_foot, 17)
        pygame.draw.circle(surface, accent, (int(l_foot[0]), int(l_foot[1])), 8)
        pygame.draw.line(surface, secondary, (shoulder_x, shoulder_y + 4), l_hand, 13)
        pygame.draw.circle(surface, accent, (int(l_hand[0]), int(l_hand[1])), 8)

        # Torso armor.
        torso_pts = [
            (shoulder_x - 20, shoulder_y),
            (shoulder_x + 20, shoulder_y),
            (hip_x + 15, hip_y + 6),
            (hip_x - 15, hip_y + 6),
        ]
        pygame.draw.polygon(surface, secondary, torso_pts)
        chest_pts = [
            (shoulder_x - 18, shoulder_y + 2),
            (shoulder_x + 18, shoulder_y + 2),
            (hip_x + 12, shoulder_y + 30),
            (hip_x - 12, shoulder_y + 30),
        ]
        pygame.draw.polygon(surface, primary, chest_pts)
        pygame.draw.line(surface, accent, (hip_x - 16, hip_y - 2), (hip_x + 16, hip_y - 2), 6)

        # Front leg.
        pygame.draw.line(surface, primary, (hip_x, hip_y), r_foot, 17)
        pygame.draw.circle(surface, accent, (int(r_foot[0]), int(r_foot[1])), 9)

        # Head + signature headgear.
        pygame.draw.circle(surface, skin, (int(head_x), int(head_y)), 18)
        if p.head_style == "visor":
            pygame.draw.arc(
                surface,
                primary,
                (int(head_x - 19), int(head_y - 20), 38, 32),
                0.1,
                math.pi - 0.1,
                7,
            )
            visor_x = int(head_x + f * 7)
            pygame.draw.rect(surface, accent, (visor_x - 9, int(head_y - 5), 18, 7), border_radius=3)
        elif p.head_style == "ronin":
            hat_pts = [
                (head_x - 32, head_y - 10),
                (head_x, head_y - 28),
                (head_x + 32, head_y - 10),
            ]
            pygame.draw.polygon(surface, primary, hat_pts)
            pygame.draw.polygon(surface, accent, hat_pts, 2)
            pygame.draw.rect(surface, (20, 14, 18), (int(head_x + f * 5) - 4, int(head_y - 4), 8, 4))
        else:
            # Volt crest
            crest = [
                (head_x - f * 6, head_y - 14),
                (head_x - f * 18, head_y - 34),
                (head_x + f * 6, head_y - 18),
                (head_x + f * 12, head_y - 30),
                (head_x + f * 14, head_y - 12),
            ]
            pygame.draw.polygon(surface, accent, crest)
            pygame.draw.rect(surface, primary, (int(head_x + f * 6) - 6, int(head_y - 4), 12, 5), border_radius=2)

        # Front arm & gauntlet.
        pygame.draw.line(surface, primary, (shoulder_x, shoulder_y + 4), r_hand, 14)
        pygame.draw.circle(surface, accent, (int(r_hand[0]), int(r_hand[1])), 9)

        # Impact glow on extended attacking limb.
        if glow_hand is not None:
            draw_glow_circle(surface, glow_hand, 26, p.accent_color, alpha=145)
            pygame.draw.circle(surface, (255, 255, 255), (int(glow_hand[0]), int(glow_hand[1])), 8)

        # Energy shield dome when blocking.
        if state in (FighterState.BLOCK, FighterState.BLOCKSTUN):
            shield_x = x + f * 38
            shield_y = y - 102 + bob
            shield = pygame.Surface((90, 160), pygame.SRCALPHA)
            pygame.draw.arc(
                shield,
                (110, 232, 255, 215),
                (12, 10, 66, 140),
                -math.pi * 0.45 if f > 0 else math.pi * 0.55,
                math.pi * 0.45 if f > 0 else math.pi * 1.45,
                6,
            )
            pygame.draw.ellipse(shield, (80, 220, 255, 48), (18, 18, 54, 124))
            surface.blit(shield, (int(shield_x - 45), int(shield_y - 80)))

    def _draw_projectile(self, surface: pygame.Surface, proj: Projectile) -> None:
        direction = 1 if proj.vx >= 0 else -1
        # Glowing trail streaks.
        for i in range(1, 5):
            tx = proj.x - direction * i * 16
            tr = max(4, proj.radius * (1.0 - i * 0.18))
            draw_glow_circle(surface, (tx, proj.y), tr * 1.4, proj.color, alpha=65 - i * 12)
        draw_glow_circle(surface, (proj.x, proj.y), proj.radius * 1.9, proj.color, alpha=115)
        pygame.draw.circle(surface, proj.accent_color, (int(proj.x), int(proj.y)), int(proj.radius * 0.9))
        pygame.draw.circle(surface, (255, 255, 255), (int(proj.x), int(proj.y)), int(proj.radius * 0.52))

    def _draw_particles(self, surface: pygame.Surface, engine: GameEngine) -> None:
        for p in engine.particles.particles:
            ratio = max(0.0, min(1.0, p.life / max(0.01, p.max_life)))
            alpha = int(255 * ratio)
            if p.shape == "ring":
                r = max(2, int(p.size))
                ring = pygame.Surface((r * 2 + 6, r * 2 + 6), pygame.SRCALPHA)
                pygame.draw.circle(ring, (*p.color, alpha), (r + 3, r + 3), r, max(1, int(4 * ratio)))
                surface.blit(ring, (int(p.x) - r - 3, int(p.y) - r - 3))
            elif p.shape == "spark":
                end_x = p.x - p.vx * 0.035
                end_y = p.y - p.vy * 0.035
                pygame.draw.line(surface, p.color, (p.x, p.y), (end_x, end_y), max(1, int(p.size * 0.65)))
            else:
                s = max(2, int(p.size * (0.4 + 0.6 * ratio)))
                dot = pygame.Surface((s * 2, s * 2), pygame.SRCALPHA)
                pygame.draw.circle(dot, (*p.color, alpha), (s, s), s)
                surface.blit(dot, (int(p.x) - s, int(p.y) - s))

        for t in engine.particles.texts:
            ratio = max(0.0, min(1.0, t.life / max(0.01, t.max_life)))
            font = self.fonts.get(int(24 * t.scale), bold=True)
            txt_surf = font.render(t.text, True, t.color)
            sh_surf = font.render(t.text, True, (0, 0, 0))
            txt_surf.set_alpha(int(255 * min(1.0, ratio * 1.4)))
            sh_surf.set_alpha(int(220 * min(1.0, ratio * 1.4)))
            rect = txt_surf.get_rect(center=(int(t.x), int(t.y)))
            surface.blit(sh_surf, (rect.x + 2, rect.y + 2))
            surface.blit(txt_surf, rect)

    def _draw_hud(
        self,
        surface: pygame.Surface,
        engine: GameEngine,
        fps: float,
        muted: bool,
    ) -> None:
        w = self.arena.width
        bar_w = 470
        bar_h = 30
        bar_y = 42

        # Center timer badge.
        timer_rect = pygame.Rect(w // 2 - 52, 22, 104, 70)
        draw_panel(surface, timer_rect, fill=(14, 18, 30), border=COLORS.accent_gold, radius=14, alpha=230)
        timer_text = "INF" if engine.mode == GameMode.TRAINING else f"{int(math.ceil(engine.round_timer)):02d}"
        timer_col = COLORS.accent_crimson if (engine.mode != GameMode.TRAINING and engine.round_timer <= 15) else COLORS.text_primary
        draw_text_centered(surface, self.fonts.get(38, bold=True), timer_text, timer_col, timer_rect.center)
        draw_text_centered(
            surface,
            self.fonts.get(12, bold=True),
            "TRAINING" if engine.mode == GameMode.TRAINING else f"ROUND {engine.round_number}",
            COLORS.accent_gold,
            (w // 2, 14),
        )

        # Health bars (P1 fills right-to-left from center outward).
        self._draw_fighter_hud_side(surface, engine.p1, pygame.Rect(w // 2 - 64 - bar_w, bar_y, bar_w, bar_h), left_side=True)
        self._draw_fighter_hud_side(surface, engine.p2, pygame.Rect(w // 2 + 64, bar_y, bar_w, bar_h), left_side=False)

        # Compact status bar at bottom-left.
        status_parts = []
        if fps > 0:
            status_parts.append(f"{int(round(fps))} FPS")
        status_parts.append("[P] PAUSE")
        status_parts.append("[V] CAM")
        status_parts.append("[M] " + ("MUTED" if muted else "SFX"))
        status_font = self.fonts.get(14, bold=True)
        status_surf = status_font.render("  •  ".join(status_parts), True, (210, 224, 248))
        badge_bg = pygame.Surface((status_surf.get_width() + 20, 26), pygame.SRCALPHA)
        pygame.draw.rect(badge_bg, (10, 14, 24, 170), badge_bg.get_rect(), border_radius=8)
        surface.blit(badge_bg, (16, self.arena.height - 38))
        surface.blit(status_surf, (26, self.arena.height - 34))

    def _draw_fighter_hud_side(
        self,
        surface: pygame.Surface,
        fighter: Fighter,
        rect: pygame.Rect,
        left_side: bool,
    ) -> None:
        p = fighter.profile
        name_font = self.fonts.get(20, bold=True)
        label = f"{p.name}"
        if left_side:
            name_surf = name_font.render(label, True, COLORS.text_primary)
            surface.blit(name_surf, (rect.left, rect.top - 26))
        else:
            name_surf = name_font.render(label, True, COLORS.text_primary)
            surface.blit(name_surf, (rect.right - name_surf.get_width(), rect.top - 26))

        # Round win gems.
        for i in range(self.arena.rounds_to_win):
            gx = rect.right - 14 - i * 24 if left_side else rect.left + 14 + i * 24
            gy = rect.top - 15
            won = i < fighter.rounds_won
            pygame.draw.circle(surface, COLORS.accent_gold if won else (36, 44, 66), (gx, gy), 8)
            pygame.draw.circle(surface, (255, 255, 255) if won else COLORS.panel_border, (gx, gy), 8, 2)

        # Health bar background.
        pygame.draw.rect(surface, (18, 22, 34), rect, border_radius=6)
        hp_pct = max(0.0, min(1.0, fighter.health / p.max_health))
        drain_pct = max(0.0, min(1.0, fighter.display_health / p.max_health))

        # Trailing white drain bar.
        drain_w = int((rect.w - 6) * drain_pct)
        if drain_w > 0:
            dx = rect.right - 3 - drain_w if left_side else rect.left + 3
            pygame.draw.rect(surface, COLORS.hp_drain, (dx, rect.top + 3, drain_w, rect.h - 6), border_radius=4)

        hp_w = int((rect.w - 6) * hp_pct)
        hp_col = COLORS.hp_green if hp_pct > 0.5 else (COLORS.hp_yellow if hp_pct > 0.25 else COLORS.hp_red)
        if hp_w > 0:
            hx = rect.right - 3 - hp_w if left_side else rect.left + 3
            pygame.draw.rect(surface, hp_col, (hx, rect.top + 3, hp_w, rect.h - 6), border_radius=4)
        pygame.draw.rect(surface, p.primary_color, rect, width=2, border_radius=6)

        # Super Energy meter below HP bar.
        e_rect = pygame.Rect(
            rect.right - 320 if left_side else rect.left,
            rect.bottom + 8,
            320,
            14,
        )
        pygame.draw.rect(surface, (14, 18, 28), e_rect, border_radius=5)
        e_pct = max(0.0, min(1.0, fighter.energy / self.arena.max_energy))
        special_ready = fighter.energy >= MOVES["SPECIAL"].energy_cost
        pulse = 0.5 + 0.5 * math.sin(self._time * 10.0)
        e_col = _lerp_color(p.primary_color, COLORS.accent_gold, pulse) if special_ready else (92, 118, 165)
        ew = int((e_rect.w - 4) * e_pct)
        if ew > 0:
            ex = e_rect.right - 2 - ew if left_side else e_rect.left + 2
            pygame.draw.rect(surface, e_col, (ex, e_rect.top + 2, ew, e_rect.h - 4), border_radius=4)
        pygame.draw.rect(surface, COLORS.panel_border, e_rect, 1, border_radius=5)

        if special_ready:
            s_font = self.fonts.get(12, bold=True)
            s_surf = s_font.render(f"SPECIAL READY: {p.special_name}", True, COLORS.accent_gold)
            sx = e_rect.right - s_surf.get_width() if left_side else e_rect.left
            surface.blit(s_surf, (sx, e_rect.bottom + 3))

        # Active combo readout.
        if fighter.combo_count >= 2:
            c_font = self.fonts.get(30, bold=True)
            c_surf = c_font.render(f"{fighter.combo_count}x COMBO", True, p.accent_color)
            cx = rect.left + 12 if left_side else rect.right - c_surf.get_width() - 12
            surface.blit(c_surf, (cx, e_rect.bottom + 26))

    def _draw_round_banners(self, surface: pygame.Surface, engine: GameEngine) -> None:
        w, h = self.arena.width, self.arena.height
        if engine.phase == MatchPhase.ROUND_INTRO:
            if engine.phase_timer > 0.58:
                self._draw_banner(surface, f"ROUND {engine.round_number}", COLORS.accent_gold, (w // 2, h // 2 - 40), 76)
            else:
                self._draw_banner(surface, "FIGHT!", COLORS.accent_crimson, (w // 2, h // 2 - 40), 92)
        elif engine.phase == MatchPhase.ROUND_KO:
            self._draw_banner(surface, "K.O.!", COLORS.accent_gold, (w // 2, h // 2 - 40), 104)
        elif engine.phase == MatchPhase.ROUND_OVER:
            if engine.round_winner_slot == 1:
                text, col = f"{engine.p1.profile.name} WINS!", engine.p1.profile.primary_color
            elif engine.round_winner_slot == 2:
                text, col = f"{engine.p2.profile.name} WINS!", engine.p2.profile.primary_color
            else:
                text, col = "DRAW!", COLORS.accent_gold
            self._draw_banner(surface, text, col, (w // 2, h // 2 - 40), 68)

    def _draw_banner(
        self,
        surface: pygame.Surface,
        text: str,
        color: tuple[int, int, int],
        center: tuple[int, int],
        size: int,
    ) -> None:
        strip = pygame.Surface((self.arena.width, 130), pygame.SRCALPHA)
        strip.fill((10, 14, 24, 155))
        pygame.draw.line(strip, color, (0, 0), (self.arena.width, 0), 3)
        pygame.draw.line(strip, color, (0, 127), (self.arena.width, 127), 3)
        surface.blit(strip, (0, center[1] - 65))
        draw_text_centered(surface, self.fonts.get(size, bold=True), text, color, center)

    def _draw_camera_pip(
        self,
        surface: pygame.Surface,
        rgb_frame: np.ndarray,
        p1_detection: Optional[GestureDetection],
        p2_detection: Optional[GestureDetection],
        large: bool = False,
    ) -> None:
        pip_w = 340 if large else 256
        pip_h = int(pip_w * 0.75)
        x0 = self.arena.width - pip_w - 18
        y0 = self.arena.height - pip_h - 18

        frame_surf = pygame.image.frombuffer(
            np.ascontiguousarray(rgb_frame).tobytes(),
            (rgb_frame.shape[1], rgb_frame.shape[0]),
            "RGB",
        )
        frame_surf = pygame.transform.smoothscale(frame_surf, (pip_w, pip_h))

        frame_rect = pygame.Rect(x0 - 4, y0 - 28, pip_w + 8, pip_h + 32)
        draw_panel(surface, frame_rect, fill=(10, 14, 24), border=COLORS.accent_cyan, radius=10, alpha=225)
        surface.blit(frame_surf, (x0, y0))

        header = "GESTURE CAM"
        if p1_detection is not None and p2_detection is not None:
            header = f"P1: {GESTURE_LABELS[p1_detection.gesture]}  |  P2: {GESTURE_LABELS[p2_detection.gesture]}"
        elif p1_detection is not None:
            header = f"CAM • {GESTURE_LABELS[p1_detection.gesture]}"
        draw_text_centered(
            surface,
            self.fonts.get(13, bold=True),
            header,
            COLORS.accent_cyan,
            (frame_rect.centerx, y0 - 13),
            shadow=False,
        )

    def _draw_training_legend(self, surface: pygame.Surface) -> None:
        panel = pygame.Rect(16, 128, 250, 198)
        draw_panel(surface, panel, alpha=190, radius=10)
        surface.blit(self.fonts.get(14, bold=True).render("GESTURE CONTROLS", True, COLORS.accent_gold), (28, 138))
        rows = [
            ("FIST", "Punch / Combo"),
            ("PEACE (2)", "Heavy Kick"),
            ("OPEN PALM", "Block Shield"),
            ("POINT L/R", "Move Fighter"),
            ("ROCK-ON", "Special Wave"),
            ("THUMBS UP", "Jump"),
        ]
        f_key = self.fonts.get(13, bold=True)
        f_val = self.fonts.get(13, bold=False)
        for idx, (gesture, action) in enumerate(rows):
            ry = 166 + idx * 24
            surface.blit(f_key.render(gesture, True, COLORS.accent_cyan), (28, ry))
            surface.blit(f_val.render(action, True, COLORS.text_primary), (126, ry))

    def _draw_pause_overlay(
        self,
        surface: pygame.Surface,
        muted: bool,
        show_camera: bool,
    ) -> None:
        dim = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        dim.fill((6, 9, 18, 175))
        surface.blit(dim, (0, 0))
        box = pygame.Rect(self.arena.width // 2 - 210, self.arena.height // 2 - 150, 420, 300)
        draw_panel(surface, box, border=COLORS.accent_cyan, radius=16, alpha=240)
        draw_text_centered(surface, self.fonts.get(40, bold=True), "PAUSED", COLORS.text_primary, (box.centerx, box.top + 52))
        lines = [
            "[P / ESC]   Resume Match",
            "[R]   Restart Round",
            f"[V]   Camera PiP: {'ON' if show_camera else 'OFF'}",
            f"[M]   Audio: {'MUTED' if muted else 'ON'}",
            "[Q]   Return to Main Menu",
        ]
        f = self.fonts.get(20, bold=False)
        for i, line in enumerate(lines):
            draw_text_centered(surface, f, line, COLORS.text_secondary, (box.centerx, box.top + 116 + i * 34), shadow=False)

    # ------------------------------------------------------------------
    # Menus & auxiliary screens
    # ------------------------------------------------------------------

    def render_menu(
        self,
        surface: pygame.Surface,
        selected_index: int,
        items: list[str],
        camera_available: bool,
        stage: StageId,
    ) -> list[pygame.Rect]:
        self.draw_stage(surface, stage)
        dim = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        dim.fill((6, 9, 20, 128))
        surface.blit(dim, (0, 0))

        w, h = self.arena.width, self.arena.height
        # Subtle animated emblem glow behind title.
        draw_glow_circle(surface, (w * 0.5, 138), 180, COLORS.accent_cyan, alpha=38)
        draw_text_centered(surface, self.fonts.get(68, bold=True), "GESTURE FIGHTERS", COLORS.text_primary, (w // 2, 122))
        draw_text_centered(surface, self.fonts.get(26, bold=True), "A I   C O M B A T   A R E N A", COLORS.accent_gold, (w // 2, 178))

        cam_status = "WEBCAM: READY" if camera_available else "WEBCAM: NOT FOUND (KEYBOARD MODE)"
        cam_col = COLORS.accent_green if camera_available else COLORS.accent_gold
        draw_text_centered(surface, self.fonts.get(15, bold=True), cam_status, cam_col, (w // 2, 224))

        rects: list[pygame.Rect] = []
        btn_w, btn_h = 340, 56
        start_y = 278
        for idx, label in enumerate(items):
            r = pygame.Rect(w // 2 - btn_w // 2, start_y + idx * 70, btn_w, btn_h)
            selected = idx == selected_index
            draw_panel(
                surface,
                r,
                fill=(28, 42, 74) if selected else (14, 18, 32),
                border=COLORS.accent_cyan if selected else COLORS.panel_border,
                alpha=235 if selected else 200,
                radius=12,
                border_width=3 if selected else 2,
            )
            draw_text_centered(
                surface,
                self.fonts.get(22, bold=True),
                label,
                COLORS.text_primary if selected else COLORS.text_secondary,
                r.center,
            )
            rects.append(r)

        draw_text_centered(
            surface,
            self.fonts.get(15, bold=False),
            "↑/↓ Navigate  •  ENTER / Click Select  •  Webcam Gestures or Keyboard Always Active",
            COLORS.text_secondary,
            (w // 2, h - 34),
            shadow=False,
        )
        return rects

    def render_character_select(
        self,
        surface: pygame.Surface,
        mode: GameMode,
        p1_idx: int,
        p2_idx: int,
        difficulty: Difficulty,
        stage: StageId,
        use_camera: bool,
        camera_available: bool,
    ) -> dict[str, pygame.Rect]:
        self.draw_stage(surface, stage)
        dim = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        dim.fill((8, 11, 22, 165))
        surface.blit(dim, (0, 0))

        w = self.arena.width
        mode_title = {
            GameMode.VS_AI: "ARCADE VS AI",
            GameMode.VS_PLAYER: "2P LOCAL VERSUS",
            GameMode.TRAINING: "TRAINING & CALIBRATION",
        }[mode]
        draw_text_centered(surface, self.fonts.get(44, bold=True), mode_title, COLORS.text_primary, (w // 2, 58))
        draw_text_centered(surface, self.fonts.get(16, bold=True), "SELECT YOUR FIGHTER & STAGE", COLORS.accent_gold, (w // 2, 98))

        clickable: dict[str, pygame.Rect] = {}
        card_w, card_h = 300, 290
        gap = 36
        total_w = len(FIGHTER_ROSTER) * card_w + (len(FIGHTER_ROSTER) - 1) * gap
        start_x = (w - total_w) // 2
        card_y = 140

        for idx, profile in enumerate(FIGHTER_ROSTER):
            r = pygame.Rect(start_x + idx * (card_w + gap), card_y, card_w, card_h)
            is_p1 = idx == p1_idx
            is_p2 = idx == p2_idx
            border_col = COLORS.accent_gold if (is_p1 and is_p2) else (profile.primary_color if (is_p1 or is_p2) else COLORS.panel_border)
            draw_panel(surface, r, border=border_col, alpha=225, radius=14, border_width=3 if (is_p1 or is_p2) else 2)

            # Badge tags.
            if is_p1:
                draw_text_centered(surface, self.fonts.get(14, bold=True), "P1", COLORS.accent_cyan, (r.left + 28, r.top + 22))
            if is_p2:
                tag = "CPU" if mode == GameMode.VS_AI else "P2"
                draw_text_centered(surface, self.fonts.get(14, bold=True), tag, COLORS.accent_crimson, (r.right - 30, r.top + 22))

            # Miniature character portrait emblem.
            cx, cy = r.centerx, r.top + 96
            draw_glow_circle(surface, (cx, cy), 46, profile.primary_color, alpha=90)
            pygame.draw.circle(surface, profile.secondary_color, (cx, cy), 38)
            pygame.draw.circle(surface, profile.primary_color, (cx, cy), 38, 3)
            pygame.draw.circle(surface, profile.skin_color, (cx, cy - 2), 18)
            if profile.head_style == "visor":
                pygame.draw.rect(surface, profile.accent_color, (cx - 12, cy - 6, 24, 7), border_radius=3)
            elif profile.head_style == "ronin":
                pygame.draw.polygon(surface, profile.primary_color, [(cx - 28, cy - 10), (cx, cy - 30), (cx + 28, cy - 10)])
            else:
                pygame.draw.polygon(surface, profile.accent_color, [(cx - 10, cy - 14), (cx, cy - 34), (cx + 10, cy - 14)])

            draw_text_centered(surface, self.fonts.get(28, bold=True), profile.name, COLORS.text_primary, (r.centerx, r.top + 158))
            draw_text_centered(surface, self.fonts.get(13, bold=True), profile.title, profile.accent_color, (r.centerx, r.top + 184))

            # Stat bars.
            stats = [
                ("HP", profile.max_health / 120.0, COLORS.hp_green),
                ("SPD", profile.move_speed / 420.0, COLORS.accent_cyan),
                ("PWR", profile.damage_multiplier / 1.25, COLORS.accent_crimson),
            ]
            for s_idx, (label, val, col) in enumerate(stats):
                sy = r.top + 210 + s_idx * 22
                surface.blit(self.fonts.get(12, bold=True).render(label, True, COLORS.text_secondary), (r.left + 26, sy))
                bar_bg = pygame.Rect(r.left + 72, sy + 2, 198, 10)
                pygame.draw.rect(surface, (10, 14, 24), bar_bg, border_radius=4)
                pygame.draw.rect(surface, col, (bar_bg.x, bar_bg.y, int(bar_bg.w * min(1.0, val)), 10), border_radius=4)

            clickable[f"p1_{idx}"] = r

        # Bottom configuration strip.
        opts_y = 468
        opt_rect_stage = pygame.Rect(w // 2 - 420, opts_y, 260, 52)
        draw_panel(surface, opt_rect_stage, border=COLORS.accent_gold, radius=10)
        draw_text_centered(
            surface,
            self.fonts.get(16, bold=True),
            f"STAGE: {'NEO-TOKYO' if stage == StageId.NEO_TOKYO else 'CRIMSON DOJO'}",
            COLORS.text_primary,
            opt_rect_stage.center,
        )
        clickable["stage"] = opt_rect_stage

        opt_rect_diff = pygame.Rect(w // 2 - 130, opts_y, 260, 52)
        draw_panel(surface, opt_rect_diff, border=COLORS.accent_crimson, radius=10)
        diff_label = f"AI LEVEL: {difficulty.value}" if mode == GameMode.VS_AI else f"P2: {FIGHTER_ROSTER[p2_idx].name}"
        draw_text_centered(surface, self.fonts.get(16, bold=True), diff_label, COLORS.text_primary, opt_rect_diff.center)
        clickable["diff_or_p2"] = opt_rect_diff

        opt_rect_cam = pygame.Rect(w // 2 + 160, opts_y, 260, 52)
        cam_text = "INPUT: CAM + KEYS" if (use_camera and camera_available) else "INPUT: KEYBOARD"
        draw_panel(surface, opt_rect_cam, border=COLORS.accent_green if (use_camera and camera_available) else COLORS.panel_border, radius=10)
        draw_text_centered(surface, self.fonts.get(16, bold=True), cam_text, COLORS.text_primary, opt_rect_cam.center)
        clickable["camera"] = opt_rect_cam

        # Action buttons.
        start_btn = pygame.Rect(w // 2 - 150, 558, 300, 62)
        draw_panel(surface, start_btn, fill=(32, 92, 132), border=COLORS.accent_cyan, radius=14, border_width=3)
        draw_text_centered(surface, self.fonts.get(28, bold=True), "FIGHT!", COLORS.text_primary, start_btn.center)
        clickable["start"] = start_btn

        back_btn = pygame.Rect(34, 34, 120, 42)
        draw_panel(surface, back_btn, radius=10)
        draw_text_centered(surface, self.fonts.get(16, bold=True), "← BACK", COLORS.text_secondary, back_btn.center)
        clickable["back"] = back_btn

        draw_text_centered(
            surface,
            self.fonts.get(14, bold=False),
            "A/D Select P1  •  ←/→ Select P2 / AI  •  S Stage  •  C Camera  •  ENTER Fight  •  ESC Back",
            COLORS.text_secondary,
            (w // 2, 668),
            shadow=False,
        )
        return clickable

    def render_controls_screen(self, surface: pygame.Surface, stage: StageId) -> pygame.Rect:
        self.draw_stage(surface, stage)
        dim = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        dim.fill((6, 9, 20, 195))
        surface.blit(dim, (0, 0))

        w = self.arena.width
        draw_text_centered(surface, self.fonts.get(44, bold=True), "CONTROLS & GESTURE GUIDE", COLORS.text_primary, (w // 2, 58))

        cards = [
            (GestureType.FIST, "CLOSED FIST", "PUNCH / 3-HIT COMBO", "Fast close-range strike", (255, 95, 70)),
            (GestureType.PEACE, "PEACE SIGN (2)", "HEAVY KICK", "Longer reach, big knockback", (255, 200, 60)),
            (GestureType.OPEN_PALM, "OPEN PALM (5)", "ENERGY BLOCK", "Cuts incoming damage ~80%", (70, 215, 255)),
            (GestureType.POINT_LEFT, "POINT LEFT / RIGHT", "MOVE FIGHTER", "Lean index left or right", (110, 255, 155)),
            (GestureType.ROCK_ON, "ROCK-ON (HORNS)", "SPECIAL WAVE", "Fires plasma (40% energy)", (210, 110, 255)),
            (GestureType.THUMBS_UP, "THUMBS UP", "JUMP / AIR STRIKE", "Leap over waves, attack mid-air", (95, 240, 220)),
        ]

        cw, ch = 360, 134
        gap_x, gap_y = 28, 22
        start_x = (w - (cw * 3 + gap_x * 2)) // 2
        start_y = 118
        for i, (gtype, title, action, desc, col) in enumerate(cards):
            row, col_i = divmod(i, 3)
            r = pygame.Rect(start_x + col_i * (cw + gap_x), start_y + row * (ch + gap_y), cw, ch)
            draw_panel(surface, r, border=col, alpha=220, radius=12)
            self._draw_gesture_icon(surface, gtype, (r.left + 58, r.centery), col)
            surface.blit(self.fonts.get(17, bold=True).render(title, True, col), (r.left + 114, r.top + 24))
            surface.blit(self.fonts.get(19, bold=True).render(action, True, COLORS.text_primary), (r.left + 114, r.top + 52))
            surface.blit(self.fonts.get(14, bold=False).render(desc, True, COLORS.text_secondary), (r.left + 114, r.top + 84))

        # Keyboard fallback box.
        kb = pygame.Rect(start_x, 444, cw * 3 + gap_x * 2, 162)
        draw_panel(surface, kb, border=COLORS.accent_gold, alpha=220, radius=12)
        surface.blit(self.fonts.get(20, bold=True).render("KEYBOARD CONTROLS (ALWAYS ACTIVE)", True, COLORS.accent_gold), (kb.left + 26, kb.top + 18))
        surface.blit(self.fonts.get(16, bold=True).render("PLAYER 1 (1P vs AI / Training):", True, COLORS.accent_cyan), (kb.left + 26, kb.top + 56))
        surface.blit(self.fonts.get(16, bold=False).render("A / D or ← / → Move  •  W / ↑ Jump  •  S / ↓ / Shift Block  •  J / Z Punch  •  K / X Kick  •  L / C Special", True, COLORS.text_primary), (kb.left + 310, kb.top + 56))
        surface.blit(self.fonts.get(16, bold=True).render("PLAYER 2 (2P Local Versus):", True, COLORS.accent_crimson), (kb.left + 26, kb.top + 92))
        surface.blit(self.fonts.get(16, bold=False).render("P1: WASD + F/G/H    |    P2: Arrows + J/K/L  (or place P1 left half & P2 right half of webcam!)", True, COLORS.text_primary), (kb.left + 310, kb.top + 92))
        surface.blit(self.fonts.get(15, bold=False).render("Global:  P / Esc Pause  •  V Toggle Camera PiP  •  M Mute SFX  •  R Rematch / Restart", True, COLORS.text_secondary), (kb.left + 26, kb.top + 126))

        back_btn = pygame.Rect(w // 2 - 120, 632, 240, 50)
        draw_panel(surface, back_btn, border=COLORS.accent_cyan, radius=12)
        draw_text_centered(surface, self.fonts.get(20, bold=True), "BACK TO MENU", COLORS.text_primary, back_btn.center)
        return back_btn

    def _draw_gesture_icon(
        self,
        surface: pygame.Surface,
        gtype: GestureType,
        center: tuple[int, int],
        color: tuple[int, int, int],
    ) -> None:
        cx, cy = center
        pygame.draw.circle(surface, (16, 22, 38), center, 40)
        pygame.draw.circle(surface, color, center, 40, 2)
        # Palm base.
        pygame.draw.rect(surface, color, (cx - 14, cy - 2, 28, 22), border_radius=8)

        def finger(dx: int, height: int, tilt: int = 0) -> None:
            pygame.draw.line(surface, color, (cx + dx, cy), (cx + dx + tilt, cy - height), 7)

        if gtype == GestureType.OPEN_PALM:
            finger(-11, 24, -4)
            finger(-4, 30, -1)
            finger(4, 28, 1)
            finger(11, 22, 4)
            pygame.draw.line(surface, color, (cx - 14, cy + 8), (cx - 26, cy - 4), 7)
        elif gtype == GestureType.PEACE:
            finger(-5, 30, -6)
            finger(5, 30, 6)
        elif gtype == GestureType.POINT_LEFT:
            pygame.draw.line(surface, color, (cx - 4, cy + 2), (cx - 28, cy - 6), 8)
        elif gtype == GestureType.ROCK_ON:
            finger(-10, 28, -4)
            finger(10, 26, 4)
        elif gtype == GestureType.THUMBS_UP:
            pygame.draw.line(surface, color, (cx, cy + 2), (cx, cy - 28), 9)
        else:
            # Closed fist knuckle line.
            pygame.draw.line(surface, (16, 22, 38), (cx - 12, cy + 4), (cx + 12, cy + 4), 2)

    def render_match_over(
        self,
        surface: pygame.Surface,
        engine: GameEngine,
        stage: StageId,
    ) -> dict[str, pygame.Rect]:
        self.render_match(surface, engine, stage=stage, show_camera=False)
        dim = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        dim.fill((6, 9, 18, 182))
        surface.blit(dim, (0, 0))

        w = self.arena.width
        panel = pygame.Rect(w // 2 - 410, 96, 820, 520)
        winner = engine.p1 if engine.match_winner_slot == 1 else engine.p2
        draw_panel(surface, panel, border=winner.profile.primary_color, radius=18, alpha=238, border_width=3)

        win_text = f"{winner.profile.name} VICTORY!"
        draw_text_centered(surface, self.fonts.get(52, bold=True), win_text, winner.profile.primary_color, (w // 2, 162))
        draw_text_centered(
            surface,
            self.fonts.get(22, bold=True),
            f"FINAL SCORE   {engine.p1.rounds_won}  -  {engine.p2.rounds_won}",
            COLORS.accent_gold,
            (w // 2, 214),
        )

        # Stats comparison table.
        rows = [
            ("HITS LANDED", str(engine.p1.stats.hits_landed), str(engine.p2.stats.hits_landed)),
            ("DAMAGE DEALT", str(int(round(engine.p1.stats.damage_dealt))), str(int(round(engine.p2.stats.damage_dealt)))),
            ("MAX COMBO", f"{engine.p1.stats.max_combo}x", f"{engine.p2.stats.max_combo}x"),
            ("BLOCKS", str(engine.p1.stats.blocks_landed), str(engine.p2.stats.blocks_landed)),
            ("SPECIALS USED", str(engine.p1.stats.specials_used), str(engine.p2.stats.specials_used)),
        ]
        surface.blit(self.fonts.get(20, bold=True).render(f"P1 • {engine.p1.profile.name}", True, engine.p1.profile.primary_color), (panel.left + 84, 256))
        p2_head = self.fonts.get(20, bold=True).render(f"P2 • {engine.p2.profile.name}", True, engine.p2.profile.primary_color)
        surface.blit(p2_head, (panel.right - 84 - p2_head.get_width(), 256))

        for i, (metric, v1, v2) in enumerate(rows):
            ry = 304 + i * 38
            draw_text_centered(surface, self.fonts.get(16, bold=True), metric, COLORS.text_secondary, (w // 2, ry), shadow=False)
            draw_text_centered(surface, self.fonts.get(22, bold=True), v1, COLORS.text_primary, (panel.left + 150, ry), shadow=False)
            draw_text_centered(surface, self.fonts.get(22, bold=True), v2, COLORS.text_primary, (panel.right - 150, ry), shadow=False)

        buttons: dict[str, pygame.Rect] = {}
        specs = [
            ("rematch", "REMATCH (R)", COLORS.accent_cyan),
            ("select", "FIGHTERS", COLORS.accent_gold),
            ("menu", "MAIN MENU", COLORS.panel_border),
        ]
        bx = w // 2 - 330
        for key, label, col in specs:
            r = pygame.Rect(bx, 526, 200, 56)
            draw_panel(surface, r, border=col, radius=12, border_width=2)
            draw_text_centered(surface, self.fonts.get(19, bold=True), label, COLORS.text_primary, r.center)
            buttons[key] = r
            bx += 230
        return buttons
