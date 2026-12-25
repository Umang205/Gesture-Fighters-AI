"""Fighter entity, state machine, hitboxes, projectiles, and match statistics."""

from collections import deque
from dataclasses import dataclass
from enum import Enum
from typing import Optional

from src.game.config import ArenaConfig, FighterProfile, MOVES, MoveData
from src.game.input_mapper import FighterInput


class FighterState(str, Enum):
    """Finite-state machine states for a fighter."""

    IDLE = "IDLE"
    WALK = "WALK"
    JUMP = "JUMP"
    BLOCK = "BLOCK"
    ATTACK = "ATTACK"
    HITSTUN = "HITSTUN"
    BLOCKSTUN = "BLOCKSTUN"
    KO = "KO"
    VICTORY = "VICTORY"


@dataclass(frozen=True)
class RectBox:
    """Axis-aligned rectangle in world coordinates."""

    x: float
    y: float
    w: float
    h: float

    @property
    def left(self) -> float:
        return self.x

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def top(self) -> float:
        return self.y

    @property
    def bottom(self) -> float:
        return self.y + self.h

    def intersects(self, other: "RectBox") -> bool:
        return (
            self.left < other.right
            and self.right > other.left
            and self.top < other.bottom
            and self.bottom > other.top
        )


@dataclass
class Projectile:
    """Energy projectile launched by a fighter's special attack."""

    owner_slot: int
    x: float
    y: float
    vx: float
    radius: float
    damage: float
    chip_damage: float
    knockback_x: float
    knockback_y: float
    hitstun: float
    blockstun: float
    hitstop: float
    shake: float
    color: tuple[int, int, int]
    accent_color: tuple[int, int, int]
    life: float = 2.4
    active: bool = True

    def hitbox(self) -> RectBox:
        return RectBox(
            x=self.x - self.radius,
            y=self.y - self.radius,
            w=self.radius * 2.0,
            h=self.radius * 2.0,
        )


@dataclass
class FighterMatchStats:
    """Accumulated match performance metrics for the post-match summary."""

    hits_landed: int = 0
    attacks_thrown: int = 0
    damage_dealt: float = 0.0
    blocks_landed: int = 0
    specials_used: int = 0
    max_combo: int = 0


class Fighter:
    """Stateful fighting game character with physics, attacks, and animation timers."""

    def __init__(
        self,
        slot: int,
        profile: FighterProfile,
        arena: ArenaConfig,
        start_x: float,
        facing: int,
    ) -> None:
        self.slot = slot
        self.profile = profile
        self.arena = arena
        self.stats = FighterMatchStats()
        self.rounds_won: int = 0
        self.scarf_trail: deque[tuple[float, float]] = deque(maxlen=10)
        self.reset_for_round(start_x=start_x, facing=facing)

    def reset_for_round(self, start_x: float, facing: int) -> None:
        self.x: float = start_x
        self.y: float = float(self.arena.floor_y)
        self.vx: float = 0.0
        self.vy: float = 0.0
        self.facing: int = 1 if facing >= 0 else -1
        self.health: float = self.profile.max_health
        self.display_health: float = self.profile.max_health
        self.energy: float = 35.0
        self.state: FighterState = FighterState.IDLE
        self.state_timer: float = 0.0
        self.anim_time: float = 0.0
        self.current_move: Optional[MoveData] = None
        self.move_has_hit: bool = False
        self.move_spawned_projectile: bool = False
        self.combo_count: int = 0
        self.combo_timer: float = 0.0
        self.flash_timer: float = 0.0
        self.attack_cooldown: float = 0.0
        self.scarf_trail.clear()
        for _ in range(8):
            self.scarf_trail.append((self.x - self.facing * 12.0, self.y - 122.0))

    @property
    def is_grounded(self) -> bool:
        return self.y >= self.arena.floor_y - 0.5

    @property
    def is_alive(self) -> bool:
        return self.health > 0.0

    @property
    def can_act(self) -> bool:
        return self.state in (FighterState.IDLE, FighterState.WALK, FighterState.BLOCK)

    def hurtbox(self) -> RectBox:
        w = self.arena.fighter_width
        h = self.arena.fighter_height
        return RectBox(x=self.x - w * 0.5, y=self.y - h, w=w, h=h)

    def active_attack_hitbox(self) -> Optional[RectBox]:
        """Return world-space hitbox while an attack's active frames are live."""
        if self.state != FighterState.ATTACK or self.current_move is None:
            return None
        if self.current_move.is_projectile or self.move_has_hit:
            return None
        t = self.state_timer
        if t < self.current_move.startup or t > (self.current_move.startup + self.current_move.active):
            return None

        move = self.current_move
        reach = move.range_x
        if self.facing > 0:
            x0 = self.x + 12.0
        else:
            x0 = self.x - 12.0 - reach
        return RectBox(
            x=x0,
            y=self.y + move.offset_y - move.height * 0.5,
            w=reach,
            h=move.height,
        )

    def attack_progress(self) -> float:
        """Normalized [0, 1] progress through the current attack animation."""
        if self.state != FighterState.ATTACK or self.current_move is None:
            return 0.0
        return min(1.0, self.state_timer / max(0.01, self.current_move.total_duration))

    def try_start_move(self, move_name: str) -> bool:
        """Attempt to transition into an attack move."""
        if move_name not in MOVES:
            return False
        move = MOVES[move_name]
        if self.energy < move.energy_cost:
            return False

        # Allow grounded cancels from idle/walk/block, or air strike while jumping.
        if move_name == "AIR_STRIKE":
            if self.state != FighterState.JUMP:
                return False
        elif not self.can_act:
            return False

        self.energy = max(0.0, self.energy - move.energy_cost)
        self.state = FighterState.ATTACK
        self.state_timer = 0.0
        self.current_move = move
        self.move_has_hit = False
        self.move_spawned_projectile = False
        self.stats.attacks_thrown += 1
        if move.is_projectile:
            self.stats.specials_used += 1
        if self.is_grounded:
            self.vx *= 0.25
        return True

    def should_spawn_projectile(self) -> bool:
        """Return True on the exact frame a special move should fire its projectile."""
        if (
            self.state == FighterState.ATTACK
            and self.current_move is not None
            and self.current_move.is_projectile
            and not self.move_spawned_projectile
            and self.state_timer >= self.current_move.startup
        ):
            self.move_spawned_projectile = True
            return True
        return False

    def create_projectile(self) -> Projectile:
        """Build the fighter's signature special projectile."""
        move = MOVES["SPECIAL"]
        dmg = move.damage * self.profile.damage_multiplier
        return Projectile(
            owner_slot=self.slot,
            x=self.x + self.facing * 52.0,
            y=self.y - 104.0,
            vx=self.facing * self.profile.projectile_speed,
            radius=self.profile.projectile_radius,
            damage=dmg,
            chip_damage=move.chip_damage * self.profile.damage_multiplier,
            knockback_x=move.knockback_x,
            knockback_y=move.knockback_y,
            hitstun=move.hitstun,
            blockstun=move.blockstun,
            hitstop=move.hitstop,
            shake=move.shake,
            color=self.profile.primary_color,
            accent_color=self.profile.accent_color,
        )

    def apply_hit(
        self,
        damage: float,
        chip_damage: float,
        knockback_x: float,
        knockback_y: float,
        hitstun: float,
        blockstun: float,
        attacker_dir: int,
    ) -> tuple[bool, float]:
        """Apply incoming attack or projectile hit.

        Returns:
            (was_blocked, actual_damage_dealt)
        """
        is_blocking = (
            self.state in (FighterState.BLOCK, FighterState.BLOCKSTUN)
            and self.is_grounded
        )
        direction = 1 if attacker_dir >= 0 else -1

        if is_blocking:
            dealt = min(self.health - 1.0, chip_damage) if self.health > 1.0 else 0.0
            dealt = max(0.0, dealt)
            self.health = max(0.0, self.health - dealt)
            self.vx = direction * knockback_x * 0.32
            self.state = FighterState.BLOCKSTUN
            self.state_timer = blockstun
            self.current_move = None
            self.energy = min(self.arena.max_energy, self.energy + 6.0)
            self.stats.blocks_landed += 1
            return True, dealt

        dealt = max(0.0, damage)
        self.health = max(0.0, self.health - dealt)
        self.vx = direction * knockback_x
        if self.is_grounded or knockback_y < -80.0:
            self.vy = knockback_y
        self.flash_timer = 0.14
        self.current_move = None
        self.energy = min(self.arena.max_energy, self.energy + 7.5)

        if self.health <= 0.0:
            self.state = FighterState.KO
            self.state_timer = 0.0
            self.vy = min(self.vy, -280.0)
            self.vx = direction * max(abs(knockback_x), 300.0)
        else:
            self.state = FighterState.HITSTUN
            self.state_timer = hitstun
        return False, dealt

    def register_landed_hit(self, damage: float) -> None:
        self.stats.hits_landed += 1
        self.stats.damage_dealt += damage
        self.combo_count += 1
        self.combo_timer = 1.45
        if self.combo_count > self.stats.max_combo:
            self.stats.max_combo = self.combo_count

    def gain_energy(self, amount: float) -> None:
        self.energy = min(self.arena.max_energy, self.energy + amount)

    def update(
        self,
        dt: float,
        cmd: FighterInput,
        opponent_x: float,
        allow_control: bool = True,
    ) -> tuple[bool, bool]:
        """Advance fighter state, animation, and physics by `dt` seconds.

        Returns:
            (jumped_this_frame, landed_this_frame)
        """
        self.anim_time += dt
        if self.flash_timer > 0.0:
            self.flash_timer = max(0.0, self.flash_timer - dt)
        if self.attack_cooldown > 0.0:
            self.attack_cooldown = max(0.0, self.attack_cooldown - dt)
        if self.combo_timer > 0.0:
            self.combo_timer -= dt
            if self.combo_timer <= 0.0:
                self.combo_count = 0

        # Smooth trailing HP drain bar for classic arcade feedback.
        if self.display_health > self.health:
            self.display_health = max(self.health, self.display_health - 48.0 * dt)
        else:
            self.display_health = self.health

        was_grounded = self.is_grounded
        jumped = False

        if allow_control and self.state != FighterState.KO:
            self.gain_energy(self.arena.passive_energy_rate * dt)

        # Update facing when controllable on the ground.
        if self.can_act and self.is_grounded and abs(opponent_x - self.x) > 8.0:
            self.facing = 1 if opponent_x > self.x else -1

        if self.state == FighterState.KO:
            self.state_timer += dt
            self.vx *= max(0.0, 1.0 - 2.6 * dt)
        elif self.state == FighterState.VICTORY:
            self.state_timer += dt
            self.vx *= max(0.0, 1.0 - 6.0 * dt)
        elif self.state in (FighterState.HITSTUN, FighterState.BLOCKSTUN):
            self.state_timer -= dt
            self.vx *= max(0.0, 1.0 - 5.2 * dt)
            if self.state_timer <= 0.0:
                self.state = FighterState.IDLE if self.is_grounded else FighterState.JUMP
                self.state_timer = 0.0
        elif self.state == FighterState.ATTACK:
            self.state_timer += dt
            self.vx *= max(0.0, 1.0 - 8.0 * dt)
            if self.current_move is None or self.state_timer >= self.current_move.total_duration:
                self.current_move = None
                self.state = FighterState.IDLE if self.is_grounded else FighterState.JUMP
                self.state_timer = 0.0
        elif allow_control:
            # Handle attack/special priority first.
            if cmd.special and self.can_act and self.try_start_move("SPECIAL"):
                pass
            elif cmd.kick and self.state == FighterState.JUMP and self.try_start_move("AIR_STRIKE"):
                pass
            elif cmd.punch and self.state == FighterState.JUMP and self.try_start_move("AIR_STRIKE"):
                pass
            elif cmd.kick and self.can_act and self.try_start_move("KICK"):
                pass
            elif cmd.punch and self.can_act and self.try_start_move("PUNCH"):
                pass
            elif cmd.block and self.is_grounded:
                self.state = FighterState.BLOCK
                self.vx = 0.0
            elif cmd.jump and self.is_grounded and self.can_act:
                self.vy = self.profile.jump_velocity
                self.y -= 2.0
                self.state = FighterState.JUMP
                jumped = True
                if cmd.move_left and not cmd.move_right:
                    self.vx = -self.profile.move_speed * 0.95
                elif cmd.move_right and not cmd.move_left:
                    self.vx = self.profile.move_speed * 0.95
            else:
                move_dir = (-1 if cmd.move_left else 0) + (1 if cmd.move_right else 0)
                if move_dir != 0:
                    speed = self.profile.move_speed
                    if not self.is_grounded:
                        speed *= 0.88
                    self.vx = move_dir * speed
                    if self.is_grounded:
                        self.state = FighterState.WALK
                else:
                    if self.is_grounded:
                        self.vx = 0.0
                        self.state = FighterState.IDLE
                    else:
                        self.vx *= max(0.0, 1.0 - 1.2 * dt)
        else:
            if self.is_grounded:
                self.vx *= max(0.0, 1.0 - 8.0 * dt)
                if self.state != FighterState.VICTORY:
                    self.state = FighterState.IDLE

        # Apply gravity and integrate position.
        if not self.is_grounded or self.vy < 0.0:
            self.vy += self.arena.gravity * dt
        self.x += self.vx * dt
        self.y += self.vy * dt

        if self.y >= self.arena.floor_y:
            self.y = float(self.arena.floor_y)
            self.vy = 0.0

        # Clamp within arena walls.
        self.x = max(self.arena.left_bound, min(self.arena.right_bound, self.x))

        landed = (not was_grounded) and self.is_grounded
        if landed and self.state == FighterState.JUMP:
            self.state = FighterState.IDLE
        elif landed and self.state == FighterState.ATTACK and self.current_move == MOVES["AIR_STRIKE"]:
            self.current_move = None
            self.state = FighterState.IDLE

        # Update dynamic scarf trail anchor near the fighter's neck.
        anchor_x = self.x - self.facing * 8.0
        anchor_y = self.y - (52.0 if self.state == FighterState.KO else 124.0)
        self.scarf_trail.appendleft((anchor_x, anchor_y))

        return jumped, landed
