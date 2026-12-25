"""Unit tests for AIOpponent decision behavior."""

import unittest

from src.game import AIOpponent, ArenaConfig, Difficulty, FIGHTER_ROSTER, Fighter, Projectile


class TestAIOpponent(unittest.TestCase):
    def setUp(self) -> None:
        self.arena = ArenaConfig()
        self.p1 = Fighter(1, FIGHTER_ROSTER[0], self.arena, start_x=300.0, facing=1)
        self.p2 = Fighter(2, FIGHTER_ROSTER[1], self.arena, start_x=800.0, facing=-1)

    def test_hard_ai_responds_to_incoming_projectile(self) -> None:
        ai = AIOpponent(difficulty=Difficulty.HARD, seed=1)
        proj = Projectile(
            owner_slot=1,
            x=640.0,
            y=self.arena.floor_y - 100.0,
            vx=700.0,
            radius=24.0,
            damage=20.0,
            chip_damage=4.0,
            knockback_x=300.0,
            knockback_y=-100.0,
            hitstun=0.4,
            blockstun=0.2,
            hitstop=0.08,
            shake=8.0,
            color=(0, 200, 255),
            accent_color=(255, 255, 255),
        )
        actions = [ai.decide(0.016, self.p2, self.p1, [proj]) for _ in range(40)]
        self.assertTrue(any(a.block or a.jump for a in actions))

    def test_ai_attacks_when_in_melee_range(self) -> None:
        ai = AIOpponent(difficulty=Difficulty.HARD, seed=7)
        self.p1.x = 500.0
        self.p2.x = 580.0
        attacked = False
        for _ in range(80):
            cmd = ai.decide(0.05, self.p2, self.p1, [])
            if cmd.punch or cmd.kick or cmd.special:
                attacked = True
                break
        self.assertTrue(attacked)


if __name__ == "__main__":
    unittest.main()
