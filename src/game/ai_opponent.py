"""Adaptive AI fighter controller with Easy, Normal, and Hard profiles."""

from dataclasses import dataclass
import random

from src.game.config import Difficulty, MOVES
from src.game.fighter import Fighter, FighterState, Projectile
from src.game.input_mapper import FighterInput


@dataclass(frozen=True)
class AIProfile:
    """Behavior tuning parameters for an AI difficulty level."""

    reaction_interval: float
    block_chance: float
    attack_chance: float
    special_chance: float
    jump_chance: float
    preferred_range: float
    aggression: float


_AI_PROFILES: dict[Difficulty, AIProfile] = {
    Difficulty.EASY: AIProfile(
        reaction_interval=0.28,
        block_chance=0.18,
        attack_chance=0.38,
        special_chance=0.12,
        jump_chance=0.06,
        preferred_range=125.0,
        aggression=0.45,
    ),
    Difficulty.NORMAL: AIProfile(
        reaction_interval=0.16,
        block_chance=0.42,
        attack_chance=0.62,
        special_chance=0.26,
        jump_chance=0.11,
        preferred_range=105.0,
        aggression=0.68,
    ),
    Difficulty.HARD: AIProfile(
        reaction_interval=0.09,
        block_chance=0.68,
        attack_chance=0.82,
        special_chance=0.38,
        jump_chance=0.15,
        preferred_range=96.0,
        aggression=0.86,
    ),
}


class AIOpponent:
    """Decision-making agent controlling Fighter 2 in VS_AI mode."""

    def __init__(self, difficulty: Difficulty = Difficulty.NORMAL, seed: int | None = None) -> None:
        self.difficulty = difficulty
        self._profile = _AI_PROFILES[difficulty]
        self._rng = random.Random(seed)
        self._decision_timer: float = 0.0
        self._current_input: FighterInput = FighterInput(source="AI")
        self._block_hold: float = 0.0

    def set_difficulty(self, difficulty: Difficulty) -> None:
        self.difficulty = difficulty
        self._profile = _AI_PROFILES[difficulty]
        self.reset()

    def reset(self) -> None:
        self._decision_timer = 0.0
        self._block_hold = 0.0
        self._current_input = FighterInput(source="AI")

    def decide(
        self,
        dt: float,
        self_fighter: Fighter,
        opponent: Fighter,
        projectiles: list[Projectile],
    ) -> FighterInput:
        """Compute the AI fighter's input for this frame."""
        if self._block_hold > 0.0:
            self._block_hold = max(0.0, self._block_hold - dt)
            return FighterInput(block=True, source="AI")

        self._decision_timer -= dt
        if self._decision_timer > 0.0:
            # Keep only sustained movement/block between decision ticks so attacks are crisp edges.
            return FighterInput(
                move_left=self._current_input.move_left,
                move_right=self._current_input.move_right,
                block=self._current_input.block,
                source="AI",
            )

        self._decision_timer = self._profile.reaction_interval * self._rng.uniform(0.8, 1.25)

        dx = opponent.x - self_fighter.x
        distance = abs(dx)
        toward_left = dx < 0
        toward_right = dx > 0

        # 1. React to incoming enemy projectiles.
        for proj in projectiles:
            if proj.owner_slot == self_fighter.slot or not proj.active:
                continue
            proj_dist = self_fighter.x - proj.x
            approaching = (proj_dist > 0 and proj.vx > 0) or (proj_dist < 0 and proj.vx < 0)
            if approaching and abs(proj_dist) < 280.0:
                roll = self._rng.random()
                if roll < self._profile.block_chance:
                    self._block_hold = 0.28
                    return FighterInput(block=True, source="AI")
                if roll < self._profile.block_chance + 0.22 and self_fighter.is_grounded:
                    return FighterInput(
                        jump=True,
                        move_left=toward_left,
                        move_right=toward_right,
                        source="AI",
                    )

        # 2. Defend against close-range enemy attacks.
        if (
            opponent.state == FighterState.ATTACK
            and distance < 145.0
            and self._rng.random() < self._profile.block_chance
        ):
            self._block_hold = 0.26
            self._current_input = FighterInput(block=True, source="AI")
            return self._current_input

        # 3. Fire special projectile from mid/long range if energy allows.
        can_special = self_fighter.energy >= MOVES["SPECIAL"].energy_cost
        if can_special and distance > 210.0 and self._rng.random() < self._profile.special_chance:
            self._current_input = FighterInput(special=True, source="AI")
            return self._current_input

        # 4. In-range melee pressure / punish.
        if distance <= 122.0 and self._rng.random() < self._profile.attack_chance:
            if not self_fighter.is_grounded:
                self._current_input = FighterInput(punch=True, source="AI")
                return self._current_input

            if can_special and opponent.state == FighterState.HITSTUN and self._rng.random() < 0.35:
                self._current_input = FighterInput(special=True, source="AI")
                return self._current_input

            if distance <= 94.0 and self._rng.random() < 0.62:
                self._current_input = FighterInput(punch=True, source="AI")
                return self._current_input

            self._current_input = FighterInput(kick=True, source="AI")
            return self._current_input

        # 5. Neutral footsies: close gap, jump in, or strafe slightly.
        if distance > self._profile.preferred_range:
            if (
                distance < 340.0
                and self_fighter.is_grounded
                and self._rng.random() < self._profile.jump_chance
            ):
                self._current_input = FighterInput(
                    jump=True,
                    move_left=toward_left,
                    move_right=toward_right,
                    source="AI",
                )
                return self._current_input

            if self._rng.random() < self._profile.aggression:
                self._current_input = FighterInput(
                    move_left=toward_left,
                    move_right=toward_right,
                    source="AI",
                )
                return self._current_input

        # Slight retreat / spacing adjustment when too close or passive.
        if self._rng.random() < 0.30:
            self._current_input = FighterInput(
                move_left=toward_right,
                move_right=toward_left,
                source="AI",
            )
            return self._current_input

        self._current_input = FighterInput(source="AI")
        return self._current_input
