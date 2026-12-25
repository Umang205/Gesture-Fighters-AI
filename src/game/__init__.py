"""Decoupled fighting game simulation engine and AI opponent."""

from src.game.ai_opponent import AIOpponent
from src.game.config import (
    ArenaConfig,
    Difficulty,
    FIGHTER_ROSTER,
    FighterProfile,
    GameMode,
    MOVES,
    MatchPhase,
    MoveData,
    StageId,
)
from src.game.engine import GameEngine, GameEvent
from src.game.fighter import Fighter, FighterMatchStats, FighterState, Projectile, RectBox
from src.game.input_mapper import FighterInput, GestureInputMapper, merge_inputs
from src.game.particles import ParticleSystem

__all__ = [
    "AIOpponent",
    "ArenaConfig",
    "Difficulty",
    "FIGHTER_ROSTER",
    "Fighter",
    "FighterInput",
    "FighterMatchStats",
    "FighterProfile",
    "FighterState",
    "GameEngine",
    "GameEvent",
    "GameMode",
    "GestureInputMapper",
    "MOVES",
    "MatchPhase",
    "MoveData",
    "ParticleSystem",
    "Projectile",
    "RectBox",
    "StageId",
    "merge_inputs",
]
