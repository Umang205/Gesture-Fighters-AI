"""Configuration, move frame data, fighter roster, and match enums."""

from dataclasses import dataclass
from enum import Enum


class GameMode(str, Enum):
    """Supported gameplay modes."""

    VS_AI = "VS_AI"
    VS_PLAYER = "VS_PLAYER"
    TRAINING = "TRAINING"


class Difficulty(str, Enum):
    """AI opponent difficulty levels."""

    EASY = "EASY"
    NORMAL = "NORMAL"
    HARD = "HARD"


class StageId(str, Enum):
    """Selectable combat arenas."""

    NEO_TOKYO = "NEO_TOKYO"
    CRIMSON_DOJO = "CRIMSON_DOJO"


class MatchPhase(str, Enum):
    """Current phase within a match."""

    ROUND_INTRO = "ROUND_INTRO"
    FIGHTING = "FIGHTING"
    ROUND_KO = "ROUND_KO"
    ROUND_OVER = "ROUND_OVER"
    MATCH_OVER = "MATCH_OVER"


@dataclass(frozen=True)
class MoveData:
    """Frame data and combat properties for a single attack."""

    name: str
    startup: float          # seconds before hitbox activates
    active: float           # seconds hitbox remains active
    recovery: float         # seconds after active frames
    damage: float           # base unscaled damage
    chip_damage: float      # damage dealt through block
    knockback_x: float      # horizontal impulse on hit
    knockback_y: float      # vertical impulse on hit
    hitstun: float          # seconds victim is stunned on hit
    blockstun: float        # seconds victim is stunned on block
    energy_gain: float      # meter gained on connect
    energy_cost: float      # meter consumed to perform move
    range_x: float          # reach in pixels from fighter center
    height: float           # hitbox height in pixels
    offset_y: float         # vertical offset from fighter feet (negative = up)
    hitstop: float          # freeze-frame impact duration
    shake: float            # screen shake magnitude
    is_projectile: bool = False

    @property
    def total_duration(self) -> float:
        return self.startup + self.active + self.recovery


MOVES: dict[str, MoveData] = {
    "PUNCH": MoveData(
        name="PUNCH",
        startup=0.07,
        active=0.10,
        recovery=0.15,
        damage=9.0,
        chip_damage=1.5,
        knockback_x=185.0,
        knockback_y=-60.0,
        hitstun=0.26,
        blockstun=0.12,
        energy_gain=9.0,
        energy_cost=0.0,
        range_x=92.0,
        height=44.0,
        offset_y=-112.0,
        hitstop=0.045,
        shake=4.0,
    ),
    "KICK": MoveData(
        name="KICK",
        startup=0.13,
        active=0.13,
        recovery=0.24,
        damage=15.0,
        chip_damage=3.0,
        knockback_x=340.0,
        knockback_y=-145.0,
        hitstun=0.38,
        blockstun=0.18,
        energy_gain=14.0,
        energy_cost=0.0,
        range_x=118.0,
        height=52.0,
        offset_y=-92.0,
        hitstop=0.075,
        shake=7.5,
    ),
    "AIR_STRIKE": MoveData(
        name="AIR_STRIKE",
        startup=0.08,
        active=0.20,
        recovery=0.14,
        damage=13.0,
        chip_damage=2.5,
        knockback_x=270.0,
        knockback_y=-90.0,
        hitstun=0.34,
        blockstun=0.16,
        energy_gain=12.0,
        energy_cost=0.0,
        range_x=104.0,
        height=56.0,
        offset_y=-80.0,
        hitstop=0.065,
        shake=6.5,
    ),
    "SPECIAL": MoveData(
        name="SPECIAL",
        startup=0.18,
        active=0.12,
        recovery=0.26,
        damage=22.0,
        chip_damage=5.0,
        knockback_x=430.0,
        knockback_y=-210.0,
        hitstun=0.48,
        blockstun=0.22,
        energy_gain=0.0,
        energy_cost=40.0,
        range_x=60.0,
        height=52.0,
        offset_y=-104.0,
        hitstop=0.10,
        shake=11.0,
        is_projectile=True,
    ),
}


@dataclass(frozen=True)
class FighterProfile:
    """Visual identity and tuned stats for a playable fighter."""

    id: str
    name: str
    title: str
    primary_color: tuple[int, int, int]
    secondary_color: tuple[int, int, int]
    accent_color: tuple[int, int, int]
    scarf_color: tuple[int, int, int]
    skin_color: tuple[int, int, int]
    special_name: str
    max_health: float = 100.0
    move_speed: float = 340.0
    jump_velocity: float = -670.0
    damage_multiplier: float = 1.0
    projectile_speed: float = 690.0
    projectile_radius: float = 24.0
    head_style: str = "visor"  # "visor", "ronin", "crest"


FIGHTER_ROSTER: tuple[FighterProfile, ...] = (
    FighterProfile(
        id="kaze",
        name="KAZE",
        title="CYBER STRIKER",
        primary_color=(40, 175, 255),
        secondary_color=(24, 40, 74),
        accent_color=(140, 245, 255),
        scarf_color=(0, 215, 255),
        skin_color=(232, 195, 168),
        special_name="PLASMA WAVE",
        max_health=100.0,
        move_speed=355.0,
        jump_velocity=-680.0,
        damage_multiplier=1.0,
        projectile_speed=720.0,
        projectile_radius=24.0,
        head_style="visor",
    ),
    FighterProfile(
        id="ryujin",
        name="RYUJIN",
        title="CRIMSON RONIN",
        primary_color=(235, 62, 74),
        secondary_color=(48, 22, 30),
        accent_color=(255, 200, 95),
        scarf_color=(255, 175, 50),
        skin_color=(224, 184, 152),
        special_name="DRAGON SLASH",
        max_health=112.0,
        move_speed=315.0,
        jump_velocity=-645.0,
        damage_multiplier=1.14,
        projectile_speed=640.0,
        projectile_radius=28.0,
        head_style="ronin",
    ),
    FighterProfile(
        id="nova",
        name="NOVA",
        title="VOLT ACROBAT",
        primary_color=(178, 92, 255),
        secondary_color=(36, 26, 58),
        accent_color=(255, 232, 95),
        scarf_color=(245, 120, 255),
        skin_color=(214, 168, 138),
        special_name="SPARK BOLT",
        max_health=94.0,
        move_speed=395.0,
        jump_velocity=-725.0,
        damage_multiplier=0.96,
        projectile_speed=820.0,
        projectile_radius=20.0,
        head_style="crest",
    ),
)


@dataclass(frozen=True)
class ArenaConfig:
    """World geometry and timing constants for the combat engine."""

    width: int = 1280
    height: int = 720
    floor_y: int = 588
    left_bound: float = 84.0
    right_bound: float = 1196.0
    gravity: float = 1850.0
    round_time_seconds: float = 99.0
    rounds_to_win: int = 2
    round_intro_duration: float = 2.0
    round_ko_duration: float = 1.6
    round_over_duration: float = 2.2
    pushbox_width: float = 66.0
    fighter_height: float = 166.0
    fighter_width: float = 72.0
    max_energy: float = 100.0
    passive_energy_rate: float = 2.5
