"""Core fighting game simulation engine decoupled from rendering and audio."""

from dataclasses import dataclass
from typing import Optional

from src.game.config import (
    ArenaConfig,
    FighterProfile,
    GameMode,
    MatchPhase,
)
from src.game.fighter import Fighter, FighterState, Projectile, RectBox
from src.game.input_mapper import FighterInput
from src.game.particles import ParticleSystem


@dataclass(frozen=True)
class GameEvent:
    """Semantic combat/match event emitted for audio & UI hooks."""

    kind: str  # "hit", "heavy_hit", "block", "special", "jump", "ko", "round_start", "fight", "victory", "clash"
    x: float = 0.0
    y: float = 0.0
    slot: int = 0


def _intersection_center(a: RectBox, b: RectBox) -> tuple[float, float]:
    left = max(a.left, b.left)
    right = min(a.right, b.right)
    top = max(a.top, b.top)
    bottom = min(a.bottom, b.bottom)
    return ((left + right) * 0.5, (top + bottom) * 0.5)


class GameEngine:
    """Runs fixed-step fighting simulation, rounds, collisions, and match state."""

    def __init__(
        self,
        p1_profile: FighterProfile,
        p2_profile: FighterProfile,
        mode: GameMode = GameMode.VS_AI,
        arena: Optional[ArenaConfig] = None,
    ) -> None:
        self.arena = arena or ArenaConfig()
        self.mode = mode
        self.p1 = Fighter(
            slot=1,
            profile=p1_profile,
            arena=self.arena,
            start_x=self.arena.width * 0.30,
            facing=1,
        )
        self.p2 = Fighter(
            slot=2,
            profile=p2_profile,
            arena=self.arena,
            start_x=self.arena.width * 0.70,
            facing=-1,
        )
        self.particles = ParticleSystem()
        self.projectiles: list[Projectile] = []
        self.events: list[GameEvent] = []

        self.round_number: int = 1
        self.round_timer: float = self.arena.round_time_seconds
        self.phase: MatchPhase = MatchPhase.ROUND_INTRO
        self.phase_timer: float = self.arena.round_intro_duration
        self.hitstop_timer: float = 0.0
        self.shake_timer: float = 0.0
        self.shake_intensity: float = 0.0
        self.ko_flash_alpha: float = 0.0
        self.round_winner_slot: Optional[int] = None  # 1, 2, or 0 for draw
        self.match_winner_slot: Optional[int] = None
        self._fight_banner_announced: bool = False
        self._training_regen_delay_p2: float = 0.0
        self._training_regen_delay_p1: float = 0.0

        self.start_match()

    def start_match(self) -> None:
        """Reset rounds, stats, and fighters to start a fresh match."""
        self.p1.rounds_won = 0
        self.p2.rounds_won = 0
        self.p1.stats = type(self.p1.stats)()
        self.p2.stats = type(self.p2.stats)()
        self.round_number = 1
        self.match_winner_slot = None
        self.start_round()

    def start_round(self) -> None:
        """Reset fighter positions, HP, projectiles, and start the intro banner."""
        self.p1.reset_for_round(start_x=self.arena.width * 0.30, facing=1)
        self.p2.reset_for_round(start_x=self.arena.width * 0.70, facing=-1)
        self.projectiles.clear()
        self.particles.clear()
        self.round_timer = self.arena.round_time_seconds
        self.hitstop_timer = 0.0
        self.shake_timer = 0.0
        self.shake_intensity = 0.0
        self.ko_flash_alpha = 0.0
        self.round_winner_slot = None
        self._fight_banner_announced = False
        self._training_regen_delay_p1 = 0.0
        self._training_regen_delay_p2 = 0.0

        if self.mode == GameMode.TRAINING:
            self.phase = MatchPhase.FIGHTING
            self.phase_timer = 0.0
            self.p1.energy = self.arena.max_energy
            self.p2.energy = self.arena.max_energy
            self._emit("fight")
        else:
            self.phase = MatchPhase.ROUND_INTRO
            self.phase_timer = self.arena.round_intro_duration
            self._emit("round_start")

    def drain_events(self) -> list[GameEvent]:
        """Consume and return events emitted since the last call."""
        events = list(self.events)
        self.events.clear()
        return events

    def get_shake_offset(self) -> tuple[float, float]:
        """Compute current screen shake offset for rendering."""
        if self.shake_timer <= 0.0 or self.shake_intensity <= 0.0:
            return (0.0, 0.0)
        import random
        mag = self.shake_intensity * min(1.0, self.shake_timer * 5.0)
        return (random.uniform(-mag, mag), random.uniform(-mag, mag))

    def _emit(self, kind: str, x: float = 0.0, y: float = 0.0, slot: int = 0) -> None:
        self.events.append(GameEvent(kind=kind, x=x, y=y, slot=slot))

    def _trigger_shake(self, intensity: float, duration: float = 0.22) -> None:
        self.shake_intensity = max(self.shake_intensity, intensity)
        self.shake_timer = max(self.shake_timer, duration)

    def update(self, dt: float, p1_input: FighterInput, p2_input: FighterInput) -> None:
        """Advance the entire simulation by `dt` seconds."""
        dt = min(max(dt, 0.0), 0.05)

        if self.shake_timer > 0.0:
            self.shake_timer = max(0.0, self.shake_timer - dt)
            if self.shake_timer <= 0.0:
                self.shake_intensity = 0.0

        if self.ko_flash_alpha > 0.0:
            self.ko_flash_alpha = max(0.0, self.ko_flash_alpha - 260.0 * dt)

        # Impact freeze-frames (hitstop) keep particles glowing slightly while fighters freeze.
        if self.hitstop_timer > 0.0:
            self.hitstop_timer = max(0.0, self.hitstop_timer - dt)
            self.particles.update(dt * 0.25)
            return

        # Slow motion during the K.O. moment for dramatic arcade polish.
        sim_dt = dt * 0.38 if self.phase == MatchPhase.ROUND_KO else dt

        if self.phase == MatchPhase.ROUND_INTRO:
            self.phase_timer -= dt
            self.p1.update(dt, FighterInput(), self.p2.x, allow_control=False)
            self.p2.update(dt, FighterInput(), self.p1.x, allow_control=False)
            self.particles.update(dt)
            if self.phase_timer <= 0.55 and not self._fight_banner_announced:
                self._fight_banner_announced = True
                self._emit("fight")
            if self.phase_timer <= 0.0:
                self.phase = MatchPhase.FIGHTING
                self.phase_timer = 0.0
            return

        if self.phase == MatchPhase.ROUND_KO:
            self.phase_timer -= dt
            self.p1.update(sim_dt, FighterInput(), self.p2.x, allow_control=False)
            self.p2.update(sim_dt, FighterInput(), self.p1.x, allow_control=False)
            self._update_projectiles(sim_dt)
            self.particles.update(dt)
            if self.phase_timer <= 0.0:
                self._advance_after_ko()
            return

        if self.phase == MatchPhase.ROUND_OVER:
            self.phase_timer -= dt
            self.p1.update(dt, FighterInput(), self.p2.x, allow_control=False)
            self.p2.update(dt, FighterInput(), self.p1.x, allow_control=False)
            self.particles.update(dt)
            if self.phase_timer <= 0.0:
                self.round_number += 1
                self.start_round()
            return

        if self.phase == MatchPhase.MATCH_OVER:
            self.p1.update(dt, FighterInput(), self.p2.x, allow_control=False)
            self.p2.update(dt, FighterInput(), self.p1.x, allow_control=False)
            self.particles.update(dt)
            return

        # Active FIGHTING phase.
        if self.mode != GameMode.TRAINING:
            self.round_timer = max(0.0, self.round_timer - dt)

        p1_jumped, p1_landed = self.p1.update(dt, p1_input, self.p2.x, allow_control=True)
        p2_jumped, p2_landed = self.p2.update(dt, p2_input, self.p1.x, allow_control=True)

        if p1_jumped:
            self.particles.spawn_dust(self.p1.x, self.arena.floor_y, count=7)
            self._emit("jump", self.p1.x, self.arena.floor_y, slot=1)
        if p1_landed:
            self.particles.spawn_dust(self.p1.x, self.arena.floor_y, count=5)
        if p2_jumped:
            self.particles.spawn_dust(self.p2.x, self.arena.floor_y, count=7)
            self._emit("jump", self.p2.x, self.arena.floor_y, slot=2)
        if p2_landed:
            self.particles.spawn_dust(self.p2.x, self.arena.floor_y, count=5)

        # Spawn special projectiles on the configured startup frame.
        for fighter in (self.p1, self.p2):
            if fighter.should_spawn_projectile():
                proj = fighter.create_projectile()
                self.projectiles.append(proj)
                self.particles.spawn_energy_burst(proj.x, proj.y, proj.color, count=14)
                self._emit("special", proj.x, proj.y, slot=fighter.slot)

        self._resolve_pushboxes()
        self._resolve_melee_combat()
        self._update_projectiles(dt)
        self.particles.update(dt)

        if self.mode == GameMode.TRAINING:
            self._update_training_regen(dt)
            return

        # Check KO or round timeout.
        if not self.p1.is_alive or not self.p2.is_alive:
            self._enter_ko()
        elif self.round_timer <= 0.0:
            self._enter_timeout()

    def _update_training_regen(self, dt: float) -> None:
        if self.p1.state == FighterState.HITSTUN:
            self._training_regen_delay_p1 = 1.6
        elif self._training_regen_delay_p1 > 0.0:
            self._training_regen_delay_p1 -= dt
        else:
            self.p1.health = min(self.p1.profile.max_health, self.p1.health + 45.0 * dt)
            self.p1.energy = min(self.arena.max_energy, self.p1.energy + 30.0 * dt)

        if self.p2.state == FighterState.HITSTUN:
            self._training_regen_delay_p2 = 1.6
        elif self._training_regen_delay_p2 > 0.0:
            self._training_regen_delay_p2 -= dt
        else:
            self.p2.health = min(self.p2.profile.max_health, self.p2.health + 45.0 * dt)
            self.p2.energy = min(self.arena.max_energy, self.p2.energy + 30.0 * dt)

        # Prevent KO in training mode.
        if self.p1.health <= 0.0:
            self.p1.health = self.p1.profile.max_health
            self.p1.state = FighterState.IDLE
        if self.p2.health <= 0.0:
            self.p2.health = self.p2.profile.max_health
            self.p2.state = FighterState.IDLE

    def _resolve_pushboxes(self) -> None:
        """Keep grounded fighters from walking directly through each other."""
        if abs(self.p1.y - self.p2.y) > self.arena.fighter_height * 0.72:
            return
        min_dist = self.arena.pushbox_width
        dx = self.p2.x - self.p1.x
        dist = abs(dx)
        if dist < min_dist:
            overlap = (min_dist - dist) * 0.5
            if dx >= 0:
                self.p1.x -= overlap
                self.p2.x += overlap
            else:
                self.p1.x += overlap
                self.p2.x -= overlap
            self.p1.x = max(self.arena.left_bound, min(self.arena.right_bound, self.p1.x))
            self.p2.x = max(self.arena.left_bound, min(self.arena.right_bound, self.p2.x))

    def _resolve_melee_combat(self) -> None:
        hb1 = self.p1.active_attack_hitbox()
        hb2 = self.p2.active_attack_hitbox()

        # Check attack clash when both active hitboxes collide directly.
        if hb1 is not None and hb2 is not None and hb1.intersects(hb2):
            cx, cy = _intersection_center(hb1, hb2)
            self.p1.move_has_hit = True
            self.p2.move_has_hit = True
            self.p1.vx = -self.p1.facing * 220.0
            self.p2.vx = -self.p2.facing * 220.0
            self.hitstop_timer = 0.08
            self._trigger_shake(8.0, 0.22)
            self.particles.spawn_energy_burst(cx, cy, (255, 240, 120), count=22)
            self.particles.spawn_text(cx, cy - 36.0, "CLASH!", (255, 238, 120), scale=1.2)
            self._emit("clash", cx, cy)
            return

        if hb1 is not None and hb1.intersects(self.p2.hurtbox()):
            self._apply_melee_hit(attacker=self.p1, defender=self.p2, hitbox=hb1)
        if hb2 is not None and hb2.intersects(self.p1.hurtbox()):
            self._apply_melee_hit(attacker=self.p2, defender=self.p1, hitbox=hb2)

    def _apply_melee_hit(self, attacker: Fighter, defender: Fighter, hitbox: RectBox) -> None:
        move = attacker.current_move
        if move is None:
            return
        attacker.move_has_hit = True
        cx, cy = _intersection_center(hitbox, defender.hurtbox())

        # Combo damage scaling prevents overwhelming bursts.
        scaling = max(0.55, 1.0 - 0.08 * attacker.combo_count)
        raw_damage = move.damage * attacker.profile.damage_multiplier * scaling
        raw_chip = move.chip_damage * attacker.profile.damage_multiplier

        blocked, dealt = defender.apply_hit(
            damage=raw_damage,
            chip_damage=raw_chip,
            knockback_x=move.knockback_x,
            knockback_y=move.knockback_y,
            hitstun=move.hitstun,
            blockstun=move.blockstun,
            attacker_dir=attacker.facing,
        )
        attacker.gain_energy(move.energy_gain * (0.5 if blocked else 1.0))

        self.hitstop_timer = max(self.hitstop_timer, move.hitstop * (0.65 if blocked else 1.0))
        self._trigger_shake(move.shake * (0.5 if blocked else 1.0), 0.18)

        if blocked:
            self.particles.spawn_block_flash(cx, cy)
            self.particles.spawn_text(cx, cy - 32.0, "BLOCK!", (110, 230, 255), scale=1.0)
            self._emit("block", cx, cy, slot=defender.slot)
        else:
            attacker.register_landed_hit(dealt)
            spark_color = attacker.profile.accent_color
            self.particles.spawn_hit_sparks(
                cx,
                cy,
                color=spark_color,
                count=22 if move.name == "KICK" else 15,
                speed=410.0 if move.name == "KICK" else 330.0,
            )
            self.particles.spawn_text(
                cx,
                cy - 30.0,
                f"-{int(round(dealt))}",
                (255, 220, 95) if move.name == "KICK" else (255, 255, 255),
                scale=1.18 if move.name == "KICK" else 1.0,
            )
            if attacker.combo_count >= 2:
                self.particles.spawn_text(
                    defender.x,
                    defender.y - 190.0,
                    f"{attacker.combo_count} HIT!",
                    attacker.profile.primary_color,
                    scale=1.22,
                    life=0.95,
                )
            event_kind = "heavy_hit" if move.name in ("KICK", "AIR_STRIKE") else "hit"
            self._emit(event_kind, cx, cy, slot=attacker.slot)

    def _update_projectiles(self, dt: float) -> None:
        # Projectile vs projectile cancellation.
        for i in range(len(self.projectiles)):
            p1 = self.projectiles[i]
            if not p1.active:
                continue
            for j in range(i + 1, len(self.projectiles)):
                p2 = self.projectiles[j]
                if not p2.active or p1.owner_slot == p2.owner_slot:
                    continue
                if p1.hitbox().intersects(p2.hitbox()):
                    p1.active = False
                    p2.active = False
                    cx = (p1.x + p2.x) * 0.5
                    cy = (p1.y + p2.y) * 0.5
                    self.particles.spawn_energy_burst(cx, cy, (255, 240, 150), count=28)
                    self.particles.spawn_text(cx, cy - 30.0, "CANCEL!", (255, 235, 130), scale=1.15)
                    self._trigger_shake(9.0, 0.22)
                    self._emit("clash", cx, cy)

        alive: list[Projectile] = []
        for proj in self.projectiles:
            if not proj.active:
                continue
            proj.life -= dt
            proj.x += proj.vx * dt
            if proj.life <= 0.0 or proj.x < -80.0 or proj.x > self.arena.width + 80.0:
                continue

            attacker = self.p1 if proj.owner_slot == 1 else self.p2
            defender = self.p2 if proj.owner_slot == 1 else self.p1

            if self.phase == MatchPhase.FIGHTING and proj.hitbox().intersects(defender.hurtbox()):
                direction = 1 if proj.vx >= 0 else -1
                blocked, dealt = defender.apply_hit(
                    damage=proj.damage,
                    chip_damage=proj.chip_damage,
                    knockback_x=proj.knockback_x,
                    knockback_y=proj.knockback_y,
                    hitstun=proj.hitstun,
                    blockstun=proj.blockstun,
                    attacker_dir=direction,
                )
                proj.active = False
                self.hitstop_timer = max(self.hitstop_timer, proj.hitstop * (0.65 if blocked else 1.0))
                self._trigger_shake(proj.shake * (0.55 if blocked else 1.0), 0.26)
                if blocked:
                    self.particles.spawn_block_flash(proj.x, proj.y)
                    self.particles.spawn_text(proj.x, proj.y - 34.0, "BLOCK!", (110, 230, 255), scale=1.1)
                    self._emit("block", proj.x, proj.y, slot=defender.slot)
                else:
                    attacker.register_landed_hit(dealt)
                    self.particles.spawn_energy_burst(proj.x, proj.y, proj.color, count=30)
                    self.particles.spawn_text(
                        proj.x,
                        proj.y - 34.0,
                        f"-{int(round(dealt))}",
                        proj.accent_color,
                        scale=1.3,
                    )
                    self._emit("heavy_hit", proj.x, proj.y, slot=attacker.slot)
                continue

            alive.append(proj)
        self.projectiles = alive

    def _enter_ko(self) -> None:
        self.phase = MatchPhase.ROUND_KO
        self.phase_timer = self.arena.round_ko_duration
        self.ko_flash_alpha = 210.0
        self._trigger_shake(16.0, 0.55)

        if self.p1.is_alive and not self.p2.is_alive:
            self.round_winner_slot = 1
            self.p2.state = FighterState.KO
            self.particles.spawn_ko_shockwave(self.p2.x, self.p2.y - 90.0, self.p1.profile.primary_color)
        elif self.p2.is_alive and not self.p1.is_alive:
            self.round_winner_slot = 2
            self.p1.state = FighterState.KO
            self.particles.spawn_ko_shockwave(self.p1.x, self.p1.y - 90.0, self.p2.profile.primary_color)
        else:
            self.round_winner_slot = 0
            self.particles.spawn_ko_shockwave(self.arena.width * 0.5, self.arena.height * 0.5, (255, 220, 120))
        self._emit("ko")

    def _enter_timeout(self) -> None:
        self.phase = MatchPhase.ROUND_KO
        self.phase_timer = self.arena.round_ko_duration
        p1_pct = self.p1.health / self.p1.profile.max_health
        p2_pct = self.p2.health / self.p2.profile.max_health
        if p1_pct > p2_pct + 0.001:
            self.round_winner_slot = 1
        elif p2_pct > p1_pct + 0.001:
            self.round_winner_slot = 2
        else:
            self.round_winner_slot = 0
        self._emit("ko")

    def _advance_after_ko(self) -> None:
        if self.round_winner_slot == 1:
            self.p1.rounds_won += 1
            self.p1.state = FighterState.VICTORY
        elif self.round_winner_slot == 2:
            self.p2.rounds_won += 1
            self.p2.state = FighterState.VICTORY

        if self.p1.rounds_won >= self.arena.rounds_to_win:
            self.match_winner_slot = 1
            self.phase = MatchPhase.MATCH_OVER
            self._emit("victory", slot=1)
        elif self.p2.rounds_won >= self.arena.rounds_to_win:
            self.match_winner_slot = 2
            self.phase = MatchPhase.MATCH_OVER
            self._emit("victory", slot=2)
        else:
            self.phase = MatchPhase.ROUND_OVER
            self.phase_timer = self.arena.round_over_duration
