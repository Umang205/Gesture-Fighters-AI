"""Unit tests for fighter physics, combat resolution, projectiles, and rounds."""

import unittest

from src.game import (
    ArenaConfig,
    FIGHTER_ROSTER,
    FighterInput,
    FighterState,
    GameEngine,
    GameMode,
    MatchPhase,
)


def _step(engine: GameEngine, p1: FighterInput, p2: FighterInput, seconds: float, dt: float = 1 / 60) -> None:
    steps = max(1, int(round(seconds / dt)))
    for _ in range(steps):
        engine.update(dt, p1, p2)


class TestGameEngine(unittest.TestCase):
    def setUp(self) -> None:
        self.arena = ArenaConfig()
        self.engine = GameEngine(
            p1_profile=FIGHTER_ROSTER[0],
            p2_profile=FIGHTER_ROSTER[1],
            mode=GameMode.VS_PLAYER,
            arena=self.arena,
        )
        # Advance past round intro to FIGHTING phase.
        _step(self.engine, FighterInput(), FighterInput(), self.arena.round_intro_duration + 0.1)
        self.assertEqual(self.engine.phase, MatchPhase.FIGHTING)

    def test_jump_and_gravity_return_to_floor(self) -> None:
        start_y = self.engine.p1.y
        self.engine.update(1 / 60, FighterInput(jump=True), FighterInput())
        self.assertLess(self.engine.p1.y, start_y)
        self.assertFalse(self.engine.p1.is_grounded)
        _step(self.engine, FighterInput(), FighterInput(), 1.2)
        self.assertTrue(self.engine.p1.is_grounded)
        self.assertEqual(self.engine.p1.y, self.arena.floor_y)

    def test_melee_punch_deals_damage_and_builds_combo(self) -> None:
        self.engine.p1.x = 500.0
        self.engine.p2.x = 572.0
        initial_hp = self.engine.p2.health
        self.engine.update(1 / 60, FighterInput(punch=True), FighterInput())
        _step(self.engine, FighterInput(), FighterInput(), 0.25)
        self.assertLess(self.engine.p2.health, initial_hp)
        self.assertEqual(self.engine.p1.stats.hits_landed, 1)

    def test_blocking_reduces_damage_to_chip(self) -> None:
        self.engine.p1.x = 500.0
        self.engine.p2.x = 572.0
        initial_hp = self.engine.p2.health
        self.engine.update(1 / 60, FighterInput(punch=True), FighterInput(block=True))
        _step(self.engine, FighterInput(), FighterInput(block=True), 0.25)
        damage_taken = initial_hp - self.engine.p2.health
        self.assertGreater(damage_taken, 0.0)
        self.assertLess(damage_taken, 4.0)
        self.assertEqual(self.engine.p2.stats.blocks_landed, 1)

    def test_special_spawns_projectile_and_consumes_energy(self) -> None:
        self.engine.p1.energy = 80.0
        self.engine.p1.x = 300.0
        self.engine.p2.x = 950.0
        self.engine.update(1 / 60, FighterInput(special=True), FighterInput())
        self.assertAlmostEqual(self.engine.p1.energy, 40.0 + self.arena.passive_energy_rate / 60.0, places=5)
        _step(self.engine, FighterInput(), FighterInput(), 0.22)
        self.assertGreaterEqual(len(self.engine.projectiles), 1)

    def test_opposing_projectiles_cancel_each_other(self) -> None:
        self.engine.p1.energy = 80.0
        self.engine.p2.energy = 80.0
        self.engine.p1.x = 300.0
        self.engine.p2.x = 980.0
        self.engine.update(1 / 60, FighterInput(special=True), FighterInput(special=True))
        _step(self.engine, FighterInput(), FighterInput(), 0.9)
        self.assertEqual(len(self.engine.projectiles), 0)

    def test_ko_advances_to_match_over_after_two_rounds(self) -> None:
        self.engine.p1.x = 500.0
        self.engine.p2.x = 572.0
        self.engine.p2.health = 5.0
        self.engine.update(1 / 60, FighterInput(punch=True), FighterInput())
        _step(self.engine, FighterInput(), FighterInput(), 0.25)
        self.assertEqual(self.engine.phase, MatchPhase.ROUND_KO)
        self.assertEqual(self.engine.p2.state, FighterState.KO)

        # Complete round 1 transition to round 2 intro + fighting.
        _step(
            self.engine,
            FighterInput(),
            FighterInput(),
            self.arena.round_ko_duration + self.arena.round_over_duration + self.arena.round_intro_duration + 0.2,
        )
        self.assertEqual(self.engine.p1.rounds_won, 1)
        self.assertEqual(self.engine.phase, MatchPhase.FIGHTING)

        # Win round 2 -> MATCH_OVER.
        self.engine.p1.x = 500.0
        self.engine.p2.x = 572.0
        self.engine.p2.health = 5.0
        self.engine.update(1 / 60, FighterInput(punch=True), FighterInput())
        _step(self.engine, FighterInput(), FighterInput(), self.arena.round_ko_duration + 0.5)
        self.assertEqual(self.engine.phase, MatchPhase.MATCH_OVER)
        self.assertEqual(self.engine.match_winner_slot, 1)

    def test_training_mode_never_kos_and_regenerates(self) -> None:
        training = GameEngine(FIGHTER_ROSTER[0], FIGHTER_ROSTER[1], mode=GameMode.TRAINING)
        training.p1.x = 500.0
        training.p2.x = 572.0
        training.p2.health = 5.0
        training.update(1 / 60, FighterInput(punch=True), FighterInput())
        _step(training, FighterInput(), FighterInput(), 0.3)
        self.assertEqual(training.phase, MatchPhase.FIGHTING)
        self.assertGreater(training.p2.health, 0.0)


if __name__ == "__main__":
    unittest.main()
