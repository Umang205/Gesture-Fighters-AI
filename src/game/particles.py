"""Particle effects and floating combat text system."""

from dataclasses import dataclass
import math
import random


@dataclass
class Particle:
    """Single visual effect particle."""

    x: float
    y: float
    vx: float
    vy: float
    life: float
    max_life: float
    size: float
    color: tuple[int, int, int]
    gravity: float = 0.0
    shape: str = "circle"  # "circle", "spark", "ring"


@dataclass
class FloatingText:
    """Rising combat feedback popup (e.g., '-15', 'BLOCK!', 'COMBO x3')."""

    x: float
    y: float
    text: str
    color: tuple[int, int, int]
    life: float
    max_life: float
    vy: float = -65.0
    scale: float = 1.0


class ParticleSystem:
    """Manages active particles and floating combat callouts."""

    def __init__(self, max_particles: int = 420) -> None:
        self._max_particles = max_particles
        self.particles: list[Particle] = []
        self.texts: list[FloatingText] = []

    def clear(self) -> None:
        self.particles.clear()
        self.texts.clear()

    def update(self, dt: float) -> None:
        alive_particles: list[Particle] = []
        for p in self.particles:
            p.life -= dt
            if p.life <= 0.0:
                continue
            p.vy += p.gravity * dt
            p.x += p.vx * dt
            p.y += p.vy * dt
            if p.shape == "ring":
                p.size += 260.0 * dt
            alive_particles.append(p)
        self.particles = alive_particles

        alive_texts: list[FloatingText] = []
        for t in self.texts:
            t.life -= dt
            if t.life <= 0.0:
                continue
            t.y += t.vy * dt
            t.vy *= 0.94
            alive_texts.append(t)
        self.texts = alive_texts

    def spawn_hit_sparks(
        self,
        x: float,
        y: float,
        color: tuple[int, int, int],
        count: int = 16,
        speed: float = 360.0,
    ) -> None:
        for _ in range(count):
            angle = random.uniform(0.0, math.tau)
            spd = random.uniform(speed * 0.35, speed * 1.15)
            self._append(
                Particle(
                    x=x,
                    y=y,
                    vx=math.cos(angle) * spd,
                    vy=math.sin(angle) * spd - 40.0,
                    life=random.uniform(0.18, 0.38),
                    max_life=0.38,
                    size=random.uniform(3.0, 6.5),
                    color=color if random.random() > 0.35 else (255, 255, 255),
                    gravity=420.0,
                    shape="spark",
                )
            )
        self._append(
            Particle(
                x=x,
                y=y,
                vx=0.0,
                vy=0.0,
                life=0.22,
                max_life=0.22,
                size=10.0,
                color=color,
                shape="ring",
            )
        )

    def spawn_block_flash(self, x: float, y: float) -> None:
        self.spawn_hit_sparks(x, y, color=(110, 225, 255), count=12, speed=260.0)

    def spawn_dust(self, x: float, y: float, count: int = 6) -> None:
        for _ in range(count):
            self._append(
                Particle(
                    x=x + random.uniform(-16.0, 16.0),
                    y=y - 2.0,
                    vx=random.uniform(-90.0, 90.0),
                    vy=random.uniform(-65.0, -15.0),
                    life=random.uniform(0.20, 0.42),
                    max_life=0.42,
                    size=random.uniform(4.0, 9.0),
                    color=(200, 200, 215),
                    gravity=-30.0,
                    shape="circle",
                )
            )

    def spawn_energy_burst(
        self,
        x: float,
        y: float,
        color: tuple[int, int, int],
        count: int = 24,
    ) -> None:
        for _ in range(count):
            angle = random.uniform(0.0, math.tau)
            spd = random.uniform(120.0, 440.0)
            self._append(
                Particle(
                    x=x,
                    y=y,
                    vx=math.cos(angle) * spd,
                    vy=math.sin(angle) * spd,
                    life=random.uniform(0.25, 0.55),
                    max_life=0.55,
                    size=random.uniform(4.0, 9.0),
                    color=color if random.random() > 0.25 else (255, 255, 255),
                    shape="circle",
                )
            )
        self._append(
            Particle(
                x=x,
                y=y,
                vx=0.0,
                vy=0.0,
                life=0.35,
                max_life=0.35,
                size=16.0,
                color=color,
                shape="ring",
            )
        )

    def spawn_ko_shockwave(self, x: float, y: float, color: tuple[int, int, int]) -> None:
        self.spawn_energy_burst(x, y, color=color, count=42)
        self._append(
            Particle(
                x=x,
                y=y,
                vx=0.0,
                vy=0.0,
                life=0.55,
                max_life=0.55,
                size=24.0,
                color=(255, 235, 160),
                shape="ring",
            )
        )

    def spawn_text(
        self,
        x: float,
        y: float,
        text: str,
        color: tuple[int, int, int],
        scale: float = 1.0,
        life: float = 0.85,
    ) -> None:
        self.texts.append(
            FloatingText(
                x=x,
                y=y,
                text=text,
                color=color,
                life=life,
                max_life=life,
                scale=scale,
            )
        )

    def _append(self, particle: Particle) -> None:
        if len(self.particles) >= self._max_particles:
            self.particles.pop(0)
        self.particles.append(particle)
