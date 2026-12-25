"""Main application loop for Gesture Fighters AI."""

from enum import Enum
import logging
import time
from typing import Optional

import numpy as np
import pygame

from src.camera import CameraConfig, CameraError, CameraManager
from src.game import (
    AIOpponent,
    ArenaConfig,
    Difficulty,
    FIGHTER_ROSTER,
    FighterInput,
    GameEngine,
    GameMode,
    GestureInputMapper,
    MatchPhase,
    StageId,
    merge_inputs,
)
from src.ui import GameRenderer, SoundEngine
from src.utils import FPSCounter
from src.vision import (
    GestureClassifier,
    GestureDetection,
    HandTracker,
    TrackedHand,
    VisionError,
    draw_hand_overlay,
)

logger = logging.getLogger(__name__)


class Screen(str, Enum):
    MENU = "MENU"
    CHAR_SELECT = "CHAR_SELECT"
    CONTROLS = "CONTROLS"
    FIGHT = "FIGHT"


class GestureFightersApp:
    """Owns the Pygame window, optional webcam vision pipeline, and game flow."""

    def __init__(
        self,
        enable_camera: bool = True,
        enable_audio: bool = True,
        camera_index: int = 0,
    ) -> None:
        self.arena = ArenaConfig()
        self._enable_camera_arg = enable_camera
        self._camera_index = camera_index
        self._enable_audio = enable_audio

        self._screen_state: Screen = Screen.MENU
        self._menu_items: list[str] = [
            "PLAY VS AI",
            "2P VERSUS",
            "TRAINING MODE",
            "CONTROLS & GESTURES",
            "QUIT",
        ]
        self._menu_idx: int = 0

        self._mode: GameMode = GameMode.VS_AI
        self._p1_idx: int = 0
        self._p2_idx: int = 1
        self._difficulty: Difficulty = Difficulty.NORMAL
        self._stage: StageId = StageId.NEO_TOKYO
        self._use_camera: bool = enable_camera
        self._show_camera_pip: bool = True
        self._paused: bool = False

        self._window: Optional[pygame.Surface] = None
        self._clock: Optional[pygame.time.Clock] = None
        self._renderer: Optional[GameRenderer] = None
        self._sound: Optional[SoundEngine] = None
        self._fps = FPSCounter(window_size=30)

        self._camera: Optional[CameraManager] = None
        self._tracker: Optional[HandTracker] = None
        self._camera_available: bool = False
        self._start_time: float = time.perf_counter()

        self._p1_classifier = GestureClassifier(smoothing_window=4, min_votes=2)
        self._p2_classifier = GestureClassifier(smoothing_window=4, min_votes=2)
        self._p1_mapper = GestureInputMapper()
        self._p2_mapper = GestureInputMapper()
        self._last_camera_overlay: Optional[np.ndarray] = None
        self._last_p1_detection: Optional[GestureDetection] = None
        self._last_p2_detection: Optional[GestureDetection] = None

        self._engine: Optional[GameEngine] = None
        self._ai = AIOpponent(difficulty=self._difficulty)

        # Pressed edge queues for crisp single-frame attack triggers.
        self._p1_edges: dict[str, bool] = {"punch": False, "kick": False, "special": False, "jump": False}
        self._p2_edges: dict[str, bool] = {"punch": False, "kick": False, "special": False, "jump": False}

    def run(self) -> None:
        """Initialize subsystems, run main loop, and guarantee clean shutdown."""
        pygame.init()
        pygame.display.set_caption("Gesture Fighters AI")
        self._window = pygame.display.set_mode((self.arena.width, self.arena.height))
        self._clock = pygame.time.Clock()
        self._renderer = GameRenderer(self.arena)
        self._sound = SoundEngine(enabled=self._enable_audio)
        self._start_time = time.perf_counter()

        if self._enable_camera_arg:
            self._init_vision()

        try:
            running = True
            while running:
                dt = self._clock.tick(60) / 1000.0
                dt = min(dt, 0.05)
                self._fps.tick(dt)
                self._renderer.tick(dt)

                running = self._handle_events()
                if not running:
                    break

                if self._screen_state == Screen.FIGHT and self._engine is not None:
                    self._update_fight(dt)

                self._render()
                pygame.display.flip()
        finally:
            self._shutdown()

    def _init_vision(self) -> None:
        try:
            config = CameraConfig(
                device_index=self._camera_index,
                frame_width=640,
                frame_height=480,
                fps=30,
                flip_horizontal=True,
            )
            camera = CameraManager(config)
            camera.open()
            tracker = HandTracker(num_hands=2)
            tracker.open()
            self._camera = camera
            self._tracker = tracker
            self._camera_available = True
            self._use_camera = True
            logger.info("Webcam + HandTracker ready.")
        except (CameraError, VisionError, Exception) as exc:
            logger.warning("Webcam/vision unavailable, using keyboard controls: %s", exc)
            self._close_vision()
            self._camera_available = False
            self._use_camera = False

    def _close_vision(self) -> None:
        if self._tracker is not None:
            self._tracker.close()
            self._tracker = None
        if self._camera is not None:
            self._camera.close()
            self._camera = None

    def _shutdown(self) -> None:
        self._close_vision()
        pygame.quit()

    def _clear_edges(self) -> None:
        for k in self._p1_edges:
            self._p1_edges[k] = False
        for k in self._p2_edges:
            self._p2_edges[k] = False

    def _start_match(self) -> None:
        self._p1_classifier.reset()
        self._p2_classifier.reset()
        self._p1_mapper.reset()
        self._p2_mapper.reset()
        self._clear_edges()
        self._paused = False
        self._ai.set_difficulty(self._difficulty)
        self._engine = GameEngine(
            p1_profile=FIGHTER_ROSTER[self._p1_idx],
            p2_profile=FIGHTER_ROSTER[self._p2_idx],
            mode=self._mode,
            arena=self.arena,
        )
        self._screen_state = Screen.FIGHT
        self._flush_engine_events()

    def _flush_engine_events(self) -> None:
        if self._engine is None or self._sound is None:
            return
        for ev in self._engine.drain_events():
            self._sound.play(ev.kind)

    def _cycle_difficulty(self, step: int = 1) -> None:
        order = [Difficulty.EASY, Difficulty.NORMAL, Difficulty.HARD]
        idx = (order.index(self._difficulty) + step) % len(order)
        self._difficulty = order[idx]

    def _toggle_stage(self) -> None:
        self._stage = StageId.CRIMSON_DOJO if self._stage == StageId.NEO_TOKYO else StageId.NEO_TOKYO

    def _play_click(self) -> None:
        if self._sound is not None:
            self._sound.play("click")

    def _handle_events(self) -> bool:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_m and self._sound is not None:
                    self._sound.toggle_mute()
                    continue
                if event.key == pygame.K_v and self._screen_state == Screen.FIGHT:
                    self._show_camera_pip = not self._show_camera_pip
                    continue

                if self._screen_state == Screen.MENU:
                    if not self._handle_menu_key(event.key):
                        return False
                elif self._screen_state == Screen.CHAR_SELECT:
                    self._handle_char_select_key(event.key)
                elif self._screen_state == Screen.CONTROLS:
                    if event.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_SPACE, pygame.K_BACKSPACE):
                        self._play_click()
                        self._screen_state = Screen.MENU
                elif self._screen_state == Screen.FIGHT:
                    self._handle_fight_key(event.key)

            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self._handle_click(event.pos)

        return True

    def _handle_menu_key(self, key: int) -> bool:
        if key in (pygame.K_UP, pygame.K_w):
            self._menu_idx = (self._menu_idx - 1) % len(self._menu_items)
            self._play_click()
        elif key in (pygame.K_DOWN, pygame.K_s):
            self._menu_idx = (self._menu_idx + 1) % len(self._menu_items)
            self._play_click()
        elif key in (pygame.K_RETURN, pygame.K_SPACE):
            return self._activate_menu_item(self._menu_idx)
        elif key == pygame.K_ESCAPE:
            return False
        return True

    def _activate_menu_item(self, idx: int) -> bool:
        self._play_click()
        if idx == 0:
            self._mode = GameMode.VS_AI
            self._screen_state = Screen.CHAR_SELECT
        elif idx == 1:
            self._mode = GameMode.VS_PLAYER
            self._screen_state = Screen.CHAR_SELECT
        elif idx == 2:
            self._mode = GameMode.TRAINING
            self._screen_state = Screen.CHAR_SELECT
        elif idx == 3:
            self._screen_state = Screen.CONTROLS
        elif idx == 4:
            return False
        return True

    def _handle_char_select_key(self, key: int) -> None:
        count = len(FIGHTER_ROSTER)
        if key == pygame.K_ESCAPE:
            self._play_click()
            self._screen_state = Screen.MENU
        elif key == pygame.K_a:
            self._p1_idx = (self._p1_idx - 1) % count
            self._play_click()
        elif key == pygame.K_d:
            self._p1_idx = (self._p1_idx + 1) % count
            self._play_click()
        elif key == pygame.K_LEFT:
            if self._mode == GameMode.VS_AI:
                self._cycle_difficulty(-1)
            else:
                self._p2_idx = (self._p2_idx - 1) % count
            self._play_click()
        elif key == pygame.K_RIGHT:
            if self._mode == GameMode.VS_AI:
                self._cycle_difficulty(1)
            else:
                self._p2_idx = (self._p2_idx + 1) % count
            self._play_click()
        elif key == pygame.K_s:
            self._toggle_stage()
            self._play_click()
        elif key == pygame.K_c and self._camera_available:
            self._use_camera = not self._use_camera
            self._play_click()
        elif key in (pygame.K_RETURN, pygame.K_SPACE):
            self._play_click()
            self._start_match()

    def _handle_fight_key(self, key: int) -> None:
        if self._engine is None:
            return

        if key in (pygame.K_p, pygame.K_ESCAPE):
            if self._engine.phase == MatchPhase.MATCH_OVER:
                self._screen_state = Screen.MENU
            else:
                self._paused = not self._paused
            self._play_click()
            return

        if self._paused:
            if key == pygame.K_q:
                self._paused = False
                self._screen_state = Screen.MENU
                self._play_click()
            elif key == pygame.K_r:
                self._paused = False
                self._engine.start_round()
                self._play_click()
            return

        if self._engine.phase == MatchPhase.MATCH_OVER:
            if key == pygame.K_r:
                self._play_click()
                self._start_match()
            elif key in (pygame.K_RETURN, pygame.K_SPACE):
                self._play_click()
                self._screen_state = Screen.CHAR_SELECT
            return

        # Record single-frame attack/jump press edges.
        if self._mode == GameMode.VS_PLAYER:
            if key == pygame.K_f:
                self._p1_edges["punch"] = True
            elif key == pygame.K_g:
                self._p1_edges["kick"] = True
            elif key == pygame.K_h:
                self._p1_edges["special"] = True
            elif key == pygame.K_w:
                self._p1_edges["jump"] = True

            if key == pygame.K_j:
                self._p2_edges["punch"] = True
            elif key == pygame.K_k:
                self._p2_edges["kick"] = True
            elif key == pygame.K_l:
                self._p2_edges["special"] = True
            elif key == pygame.K_UP:
                self._p2_edges["jump"] = True
        else:
            if key in (pygame.K_j, pygame.K_z):
                self._p1_edges["punch"] = True
            elif key in (pygame.K_k, pygame.K_x):
                self._p1_edges["kick"] = True
            elif key in (pygame.K_l, pygame.K_c):
                self._p1_edges["special"] = True
            elif key in (pygame.K_w, pygame.K_UP):
                self._p1_edges["jump"] = True

    def _handle_click(self, pos: tuple[int, int]) -> None:
        if self._renderer is None or self._window is None:
            return
        if self._screen_state == Screen.MENU:
            rects = self._renderer.render_menu(
                self._window,
                self._menu_idx,
                self._menu_items,
                self._camera_available,
                self._stage,
            )
            for idx, r in enumerate(rects):
                if r.collidepoint(pos):
                    self._menu_idx = idx
                    if not self._activate_menu_item(idx):
                        pygame.event.post(pygame.event.Event(pygame.QUIT))
                    return
        elif self._screen_state == Screen.CHAR_SELECT:
            clickable = self._renderer.render_character_select(
                self._window,
                self._mode,
                self._p1_idx,
                self._p2_idx,
                self._difficulty,
                self._stage,
                self._use_camera,
                self._camera_available,
            )
            for key, r in clickable.items():
                if not r.collidepoint(pos):
                    continue
                self._play_click()
                if key.startswith("p1_"):
                    self._p1_idx = int(key.split("_")[1])
                elif key == "stage":
                    self._toggle_stage()
                elif key == "diff_or_p2":
                    if self._mode == GameMode.VS_AI:
                        self._cycle_difficulty(1)
                    else:
                        self._p2_idx = (self._p2_idx + 1) % len(FIGHTER_ROSTER)
                elif key == "camera" and self._camera_available:
                    self._use_camera = not self._use_camera
                elif key == "start":
                    self._start_match()
                elif key == "back":
                    self._screen_state = Screen.MENU
                return
        elif self._screen_state == Screen.CONTROLS:
            back_btn = self._renderer.render_controls_screen(self._window, self._stage)
            if back_btn.collidepoint(pos):
                self._play_click()
                self._screen_state = Screen.MENU
        elif self._screen_state == Screen.FIGHT and self._engine is not None:
            if self._engine.phase == MatchPhase.MATCH_OVER:
                buttons = self._renderer.render_match_over(self._window, self._engine, self._stage)
                for key, r in buttons.items():
                    if not r.collidepoint(pos):
                        continue
                    self._play_click()
                    if key == "rematch":
                        self._start_match()
                    elif key == "select":
                        self._screen_state = Screen.CHAR_SELECT
                    elif key == "menu":
                        self._screen_state = Screen.MENU
                    return

    def _poll_camera_inputs(self, dt: float) -> tuple[FighterInput, FighterInput]:
        if not (self._use_camera and self._camera_available and self._camera and self._tracker):
            self._last_camera_overlay = None
            return FighterInput(), FighterInput()

        result = self._camera.read_frame()
        if not result.success or result.frame is None:
            return FighterInput(), FighterInput()

        ts_ms = int((time.perf_counter() - self._start_time) * 1000.0)
        hands = self._tracker.detect(result.frame, ts_ms)

        p1_hand: Optional[TrackedHand] = None
        p2_hand: Optional[TrackedHand] = None

        if self._mode == GameMode.VS_PLAYER:
            # Split the webcam frame horizontally into P1 (left) and P2 (right) zones.
            for h in hands:
                if h.center_x < 0.5 and p1_hand is None:
                    p1_hand = h
                elif h.center_x >= 0.5 and p2_hand is None:
                    p2_hand = h
        else:
            # Single-player: pick the most prominent (first/closest) detected hand.
            if hands:
                p1_hand = hands[0]

        det1 = self._p1_classifier.update(p1_hand)
        self._last_p1_detection = det1
        cam_p1 = self._p1_mapper.map_gesture(det1, dt)

        if self._mode == GameMode.VS_PLAYER:
            det2 = self._p2_classifier.update(p2_hand)
            self._last_p2_detection = det2
            cam_p2 = self._p2_mapper.map_gesture(det2, dt)
            self._last_camera_overlay = draw_hand_overlay(
                result.frame,
                det1,
                player_tag="P1",
                draw_zone_divider=True,
                secondary_detection=det2,
            )
        else:
            self._last_p2_detection = None
            cam_p2 = FighterInput()
            self._last_camera_overlay = draw_hand_overlay(
                result.frame,
                det1,
                player_tag="P1",
                draw_zone_divider=False,
            )
        return cam_p1, cam_p2

    def _read_keyboard_inputs(self) -> tuple[FighterInput, FighterInput]:
        keys = pygame.key.get_pressed()
        if self._mode == GameMode.VS_PLAYER:
            kb_p1 = FighterInput(
                move_left=bool(keys[pygame.K_a]),
                move_right=bool(keys[pygame.K_d]),
                block=bool(keys[pygame.K_s]),
                jump=self._p1_edges["jump"],
                punch=self._p1_edges["punch"],
                kick=self._p1_edges["kick"],
                special=self._p1_edges["special"],
                source="KEYS",
            )
            kb_p2 = FighterInput(
                move_left=bool(keys[pygame.K_LEFT]),
                move_right=bool(keys[pygame.K_RIGHT]),
                block=bool(keys[pygame.K_DOWN]),
                jump=self._p2_edges["jump"],
                punch=self._p2_edges["punch"],
                kick=self._p2_edges["kick"],
                special=self._p2_edges["special"],
                source="KEYS",
            )
        else:
            kb_p1 = FighterInput(
                move_left=bool(keys[pygame.K_a] or keys[pygame.K_LEFT]),
                move_right=bool(keys[pygame.K_d] or keys[pygame.K_RIGHT]),
                block=bool(keys[pygame.K_s] or keys[pygame.K_DOWN] or keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]),
                jump=self._p1_edges["jump"],
                punch=self._p1_edges["punch"],
                kick=self._p1_edges["kick"],
                special=self._p1_edges["special"],
                source="KEYS",
            )
            kb_p2 = FighterInput()

        self._clear_edges()
        return kb_p1, kb_p2

    def _update_fight(self, dt: float) -> None:
        if self._engine is None:
            return
        if self._paused:
            self._clear_edges()
            return

        cam_p1, cam_p2 = self._poll_camera_inputs(dt)
        kb_p1, kb_p2 = self._read_keyboard_inputs()
        p1_input = merge_inputs(cam_p1, kb_p1)

        if self._mode == GameMode.VS_AI:
            p2_input = self._ai.decide(dt, self._engine.p2, self._engine.p1, self._engine.projectiles)
        elif self._mode == GameMode.TRAINING:
            # Passive sparring partner in Training mode.
            p2_input = FighterInput()
        else:
            p2_input = merge_inputs(cam_p2, kb_p2)

        self._engine.update(dt, p1_input, p2_input)
        self._flush_engine_events()

    def _render(self) -> None:
        if self._window is None or self._renderer is None:
            return
        if self._screen_state == Screen.MENU:
            self._renderer.render_menu(
                self._window,
                self._menu_idx,
                self._menu_items,
                self._camera_available,
                self._stage,
            )
        elif self._screen_state == Screen.CHAR_SELECT:
            self._renderer.render_character_select(
                self._window,
                self._mode,
                self._p1_idx,
                self._p2_idx,
                self._difficulty,
                self._stage,
                self._use_camera,
                self._camera_available,
            )
        elif self._screen_state == Screen.CONTROLS:
            self._renderer.render_controls_screen(self._window, self._stage)
        elif self._screen_state == Screen.FIGHT and self._engine is not None:
            if self._engine.phase == MatchPhase.MATCH_OVER:
                self._renderer.render_match_over(self._window, self._engine, self._stage)
            else:
                self._renderer.render_match(
                    self._window,
                    self._engine,
                    stage=self._stage,
                    camera_frame_rgb=self._last_camera_overlay if self._use_camera else None,
                    show_camera=self._show_camera_pip and self._use_camera and self._camera_available,
                    p1_detection=self._last_p1_detection,
                    p2_detection=self._last_p2_detection if self._mode == GameMode.VS_PLAYER else None,
                    fps=self._fps.fps,
                    muted=self._sound.muted if self._sound else True,
                    paused=self._paused,
                )
