"""Transparent always-on-top 3D burning cyan sun orb (PySide6 + OpenGL GLSL shader)."""

from __future__ import annotations

import array
import math
import random
import time

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QAction,
    QColor,
    QOpenGLFunctions,
    QPainter,
    QPen,
    QSurfaceFormat,
    QVector2D,
    QVector3D,
)
from PySide6.QtOpenGL import QOpenGLBuffer, QOpenGLShader, QOpenGLShaderProgram
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtWidgets import QMenu

from cuotian.ui.tray import is_autostart_enabled, set_autostart


STATES = {
    "idle":      {"speed": 0.18, "corona": 1.85, "turb": 1.15, "color": None},
    "listening": {"speed": 0.36, "corona": 2.25, "turb": 1.75, "color": None},
    "thinking":  {"speed": 0.95, "corona": 2.00, "turb": 2.60, "color": None},
    "speaking":  {"speed": 0.42, "corona": 2.30, "turb": 1.95, "color": None},
    "claude":    {"speed": 0.55, "corona": 2.05, "turb": 2.00, "color": "#fb923c"},
}

THEME_COLORS = [
    ("Cyan (Default)", "#22d3ee"),
    ("Purple", "#a855f7"),
    ("Red", "#ef4444"),
    ("Green", "#22c55e"),
    ("Gold", "#f59e0b"),
]

# Full-screen quad vertex shader
VERTEX_SHADER = """
#version 120
attribute vec2 aPos;
void main() {
    gl_Position = vec4(aPos, 0.0, 1.0);
}
"""

# Exact 3D burning sun FBM plasma & corona fragment shader from the approved mockup
FRAGMENT_SHADER = """
#version 120
uniform vec2 uRes;
uniform float uTime;
uniform vec3 uColor;
uniform float uPulse;
uniform float uSpeed;
uniform float uCorona;
uniform float uTurb;

float hash(vec3 p) {
    p = fract(p * 0.3183099 + 0.1);
    p *= 17.0;
    return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
}

float noise(vec3 x) {
    vec3 i = floor(x);
    vec3 f = fract(x);
    f = f * f * (3.0 - 2.0 * f);
    return mix(
        mix(mix(hash(i), hash(i + vec3(1.0, 0.0, 0.0)), f.x),
            mix(hash(i + vec3(0.0, 1.0, 0.0)), hash(i + vec3(1.0, 1.0, 0.0)), f.x), f.y),
        mix(mix(hash(i + vec3(0.0, 0.0, 1.0)), hash(i + vec3(1.0, 0.0, 1.0)), f.x),
            mix(hash(i + vec3(0.0, 1.0, 1.0)), hash(i + vec3(1.0, 1.0, 1.0)), f.x), f.y),
        f.z
    );
}

float fbm(vec3 p) {
    float v = 0.0;
    float a = 0.5;
    for (int i = 0; i < 5; i++) {
        v += a * noise(p);
        p = p * 2.03 + vec3(1.7, 9.2, 3.1);
        a *= 0.5;
    }
    return v;
}

mat3 rotY(float a) {
    float c = cos(a), s = sin(a);
    return mat3(c, 0.0, -s,  0.0, 1.0, 0.0,  s, 0.0, c);
}

mat3 rotX(float a) {
    float c = cos(a), s = sin(a);
    return mat3(1.0, 0.0, 0.0,  0.0, c, s,  0.0, -s, c);
}

void main() {
    vec2 uv = (gl_FragCoord.xy - 0.5 * uRes) / (0.5 * uRes.y);
    float r = 0.33 * (1.0 + uPulse);
    float d = length(uv);
    float t = uTime;
    vec3 hot = mix(uColor, vec3(1.0), 0.75);
    vec3 col = vec3(0.0);

    // 3D burning plasma sphere
    if (d < r) {
        float z = sqrt(r * r - d * d);
        vec3 n = vec3(uv, z) / r;
        vec3 p = rotX(0.35) * rotY(t * uSpeed) * n;
        float f = fbm(p * 3.2 + vec3(0.0, 0.0, t * 0.12 * uTurb));
        float g = fbm(p * 8.0 - vec3(t * 0.25 * uTurb));
        float s = f * 0.65 + g * 0.35;
        float mu = n.z;
        vec3 base = mix(uColor * 0.45, hot, smoothstep(0.35, 0.8, s));
        base += hot * pow(s, 4.0) * 1.9;
        col = base * (0.52 + 0.48 * pow(mu, 0.55)) * 1.75;
        col += uColor * pow(1.0 - mu, 2.8) * 1.6;
        col += hot * pow(mu, 8.0) * 0.55;
    }

    // Wide blazing solar corona + long sun rays + soft atmospheric halo
    float od = max(d - r, 0.0);
    float ang = atan(uv.y, uv.x);
    vec3 cp = vec3(cos(ang), sin(ang), 0.0) * 1.7;
    float n1 = fbm(cp + vec3(0.0, 0.0, t * 0.35 * uTurb) + vec3(d * 2.2 - t * 0.55));
    float n2 = fbm(cp * 2.3 - vec3(0.0, 0.0, t * 0.50 * uTurb));
    float flame = exp(-od * max(1.8, 7.8 - uCorona * 2.6) / (0.38 + n1 * 1.45));
    float rays  = exp(-od * 2.15 / (0.20 + n2 * n2 * 2.2)) * 0.85;
    float halo  = exp(-od * 2.1) * 0.46;
    float outside = step(r, d);
    col += outside * (uColor * (flame * 1.55 + rays * uCorona * 0.95 + halo) + hot * flame * flame * 0.85);
    col += hot * exp(-abs(d - r) * 40.0) * 0.72;

    // Fade softly to 0 near the edges of the window so there is never a hard cutoff
    float edgeFade = 1.0 - smoothstep(0.72, 0.98, d);
    col *= edgeFade;

    // HDR tone mapping
    col = 1.0 - exp(-col * 1.25);
    float a = clamp(max(max(col.r, col.g), col.b), 0.0, 1.0);
    gl_FragColor = vec4(col, a);
}
"""


def _hex_to_rgb01(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    if len(h) != 6:
        return (0.133, 0.827, 0.933)
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0)


class SunOrbWidget(QOpenGLWidget):
    clicked = Signal()
    moved = Signal(QPoint)
    color_changed = Signal(str)
    listen_requested = Signal()
    wake_toggled = Signal(bool)
    enroll_requested = Signal()
    speaker_lock_toggled = Signal(bool)
    guest_mode_toggled = Signal(bool)
    hide_requested = Signal()
    quit_requested = Signal()

    def __init__(
        self,
        assistant_name: str = "Cuotian",
        color: str = "#22d3ee",
        wake_word: str = "hey cuotian",
        wake_enabled: bool = True,
        speaker_lock: bool = True,
    ):
        super().__init__()
        self.assistant_name = assistant_name
        self.theme_color = color
        self.wake_word = wake_word
        self.wake_enabled = wake_enabled
        self.speaker_lock = speaker_lock
        self.guest_mode = False
        self.state = "idle"
        self.has_unread = False

        # Request 8-bit alpha channel for true per-pixel transparency
        fmt = QSurfaceFormat()
        fmt.setAlphaBufferSize(8)
        fmt.setSamples(4)
        self.setFormat(fmt)

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_AlwaysStackOnTop, True)
        self.setFixedSize(300, 300)
        self.setCursor(Qt.CursorShape.OpenHandCursor)

        # OpenGL objects (initialized in initializeGL)
        self._program: QOpenGLShaderProgram | None = None
        self._vbo: QOpenGLBuffer | None = None
        self._gl: QOpenGLFunctions | None = None
        self._u: dict[str, int] = {}
        self._pos_loc: int = -1

        # Animation state
        self._last = time.perf_counter()
        self._time_acc = 0.0
        self._cur_speed = 0.18
        self._cur_corona = 1.85
        self._cur_turb = 1.15
        self._cur_rgb = list(_hex_to_rgb01(color))
        self._audio = 0.0
        self._live_audio = 0.0
        self._pulse = 0.0

        # 3D orbiting particles
        rng = random.Random(42)
        self._particles = [
            {
                "th": rng.uniform(0, math.tau),
                "R": rng.uniform(58, 112),
                "tilt": rng.uniform(0.3, 1.2) * rng.choice([-1, 1]),
                "rot": rng.uniform(0, math.pi),
                "sp": rng.uniform(0.18, 0.55) * rng.choice([-1, 1]),
                "sz": rng.uniform(0.8, 1.9),
            }
            for _ in range(44)
        ]

        # Drag tracking
        self._drag_origin: QPoint | None = None
        self._win_origin: QPoint | None = None
        self._moved_flag = False

        # 60 FPS loop
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)

    def set_state(self, state: str) -> None:
        if state in STATES:
            self.state = state
            if state not in ("listening", "speaking"):
                self._live_audio = 0.0

    def set_audio_level(self, level: float) -> None:
        self._live_audio = max(0.0, min(1.0, float(level)))

    def set_unread(self, unread: bool) -> None:
        self.has_unread = unread

    def set_theme_color(self, hex_color: str) -> None:
        self.theme_color = hex_color
        self.color_changed.emit(hex_color)

    def active_hex(self) -> str:
        return STATES[self.state]["color"] or self.theme_color

    def _tick(self) -> None:
        now = time.perf_counter()
        dt = min(0.05, now - self._last)
        self._last = now

        s = STATES[self.state]
        k = 1.0 - math.pow(0.02, dt)
        self._cur_speed += (s["speed"] - self._cur_speed) * k
        self._cur_corona += (s["corona"] - self._cur_corona) * k
        self._cur_turb += (s["turb"] - self._cur_turb) * k
        tr, tg, tb = _hex_to_rgb01(self.active_hex())
        self._cur_rgb[0] += (tr - self._cur_rgb[0]) * k
        self._cur_rgb[1] += (tg - self._cur_rgb[1]) * k
        self._cur_rgb[2] += (tb - self._cur_rgb[2]) * k

        self._time_acc += dt * (0.6 + self._cur_turb * 0.4)

        if self.state == "listening":
            target = max(self._live_audio, 0.15 + 0.12 * abs(math.sin(now * 5.0)))
        elif self.state == "speaking":
            target = max(self._live_audio, 0.12 + 0.10 * abs(math.sin(now * 6.0)))
        else:
            target = 0.0
        self._audio += (target - self._audio) * min(1.0, dt * 18.0)

        pulse = math.sin(now * 1.5) * 0.025 + self._audio * 0.12
        if self.state == "thinking":
            pulse += math.sin(now * 4.0) * 0.02
        self._pulse = pulse

        p_speed = 3.0 if self.state == "thinking" else (0.6 if self.state == "idle" else 1.4)
        for pt in self._particles:
            pt["th"] += pt["sp"] * dt * p_speed

        self.update()

    # ---- OpenGL lifecycle ----
    def initializeGL(self) -> None:
        self._gl = QOpenGLFunctions(self.context())
        self._gl.initializeOpenGLFunctions()
        self._gl.glClearColor(0.0, 0.0, 0.0, 0.0)

        prog = QOpenGLShaderProgram(self)
        if not prog.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Vertex, VERTEX_SHADER):
            raise RuntimeError(f"Vertex shader failed: {prog.log()}")
        if not prog.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Fragment, FRAGMENT_SHADER):
            raise RuntimeError(f"Fragment shader failed: {prog.log()}")
        if not prog.link():
            raise RuntimeError(f"Shader link failed: {prog.log()}")
        self._program = prog
        self._pos_loc = prog.attributeLocation("aPos")
        self._u = {
            name: prog.uniformLocation(name)
            for name in ("uRes", "uTime", "uColor", "uPulse", "uSpeed", "uCorona", "uTurb")
        }

        quad = array.array("f", [-1.0, -1.0, 1.0, -1.0, -1.0, 1.0, -1.0, 1.0, 1.0, -1.0, 1.0, 1.0])
        vbo = QOpenGLBuffer(QOpenGLBuffer.Type.VertexBuffer)
        vbo.create()
        vbo.bind()
        vbo.allocate(quad.tobytes(), len(quad) * 4)
        vbo.release()
        self._vbo = vbo

    def paintGL(self) -> None:
        if not self._gl or not self._program or not self._vbo:
            return

        dpr = self.devicePixelRatioF()
        pw, ph = int(self.width() * dpr), int(self.height() * dpr)

        self._gl.glViewport(0, 0, pw, ph)
        self._gl.glClearColor(0.0, 0.0, 0.0, 0.0)
        self._gl.glClear(0x00004000)  # GL_COLOR_BUFFER_BIT

        self._program.bind()
        self._vbo.bind()

        self._program.setUniformValue(self._u["uRes"], QVector2D(float(pw), float(ph)))
        self._program.setUniformValue(self._u["uTime"], float(self._time_acc))
        self._program.setUniformValue(
            self._u["uColor"], QVector3D(self._cur_rgb[0], self._cur_rgb[1], self._cur_rgb[2])
        )
        self._program.setUniformValue(self._u["uPulse"], float(self._pulse))
        self._program.setUniformValue(self._u["uSpeed"], float(self._cur_speed))
        self._program.setUniformValue(self._u["uCorona"], float(self._cur_corona + self._audio * 0.8))
        self._program.setUniformValue(self._u["uTurb"], float(self._cur_turb))

        self._program.enableAttributeArray(self._pos_loc)
        self._program.setAttributeBuffer(self._pos_loc, 0x1406, 0, 2, 0)  # GL_FLOAT = 0x1406

        self._gl.glDrawArrays(0x0004, 0, 6)  # GL_TRIANGLES = 0x0004

        self._program.disableAttributeArray(self._pos_loc)
        self._vbo.release()
        self._program.release()

        # Overlay 3D orbiting particles + thinking arcs + unread dot via QPainter
        self._paint_overlay()

    def _paint_overlay(self) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        cx, cy = self.width() / 2.0, self.height() / 2.0
        sr = 0.33 * (1.0 + self._pulse) * (self.height() / 2.0)
        r, g, b = (int(c * 255) for c in self._cur_rgb)
        now = time.perf_counter()

        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
        p.setPen(Qt.PenStyle.NoPen)
        for pt in self._particles:
            th = pt["th"]
            x = math.cos(th) * pt["R"]
            y = math.sin(th) * pt["R"] * math.cos(pt["tilt"])
            z = math.sin(th) * pt["R"] * math.sin(pt["tilt"])
            cr, sn = math.cos(pt["rot"]), math.sin(pt["rot"])
            px = cx + (x * cr - y * sn) * 0.9
            py = cy + (x * sn + y * cr) * 0.9
            if z < 0 and math.hypot(px - cx, py - cy) < sr:
                continue  # hidden behind the 3D sun
            depth = (z / pt["R"] + 1.0) * 0.5
            alpha = int((0.25 + depth * 0.65) * 255)
            p.setBrush(QColor(r, g, b, alpha))
            rad = (pt["sz"] + depth * 0.8) * 0.95
            p.drawEllipse(QPointF(px, py), rad, rad)

        if self.state in ("thinking", "claude"):
            for i in range(3):
                p.save()
                p.translate(cx, cy)
                p.rotate(-22 + i * 32)
                rx = sr + 14 + i * 8
                ry = rx * 0.35
                pen = QPen(QColor(r, g, b, int((0.78 - i * 0.18) * 255)), 2.2)
                pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                p.setPen(pen)
                p.setBrush(Qt.BrushStyle.NoBrush)
                speed = 140 if self.state == "thinking" else 85
                start = int(((now * speed * (-1 if i % 2 else 1)) + i * 120) % 360)
                p.drawArc(QRectF(-rx, -ry, rx * 2, ry * 2), start * 16, 125 * 16)
                p.restore()
        elif self.state == "listening":
            for i in range(3):
                prog = (now * 0.8 + i / 3.0) % 1.0
                rr = sr + prog * 48.0
                pen = QPen(QColor(r, g, b, int((1.0 - prog) * 145)), 1.6)
                p.setPen(pen)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(QPointF(cx, cy), rr, rr)

        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        if self.has_unread:
            dx, dy = cx + sr * 0.82, cy - sr * 0.82
            p.setPen(QPen(QColor(6, 14, 24, 230), 2.0))
            p.setBrush(QColor(239, 68, 68))
            p.drawEllipse(QPointF(dx, dy), 6.0, 6.0)

        p.end()

    # ---- Mouse drag, click, right-click menu ----
    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_origin = event.globalPosition().toPoint()
            self._win_origin = self.pos()
            self._moved_flag = False
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
        elif event.button() == Qt.MouseButton.RightButton:
            self._show_context_menu(event.globalPosition().toPoint())
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if self._drag_origin is not None and self._win_origin is not None:
            delta = event.globalPosition().toPoint() - self._drag_origin
            if not self._moved_flag and (abs(delta.x()) + abs(delta.y())) < 5:
                return
            self._moved_flag = True
            new_pos = self._win_origin + delta
            self.move(new_pos)
            self.moved.emit(new_pos)
            event.accept()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._drag_origin is not None:
            was_moved = self._moved_flag
            self._drag_origin = None
            self._win_origin = None
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            if not was_moved:
                self.clicked.emit()
            event.accept()

    def _show_context_menu(self, global_pos: QPoint) -> None:
        menu = QMenu(self)
        menu.setStyleSheet(
            """
            QMenu {
                background-color: #0b1424;
                color: #e2e8f0;
                border: 1px solid rgba(34, 211, 238, 0.35);
                border-radius: 8px;
                padding: 6px;
                font-family: "Segoe UI";
                font-size: 12px;
            }
            QMenu::item { padding: 6px 14px; border-radius: 5px; }
            QMenu::item:selected { background-color: rgba(34, 211, 238, 0.2); }
            QMenu::separator { height: 1px; background: rgba(255,255,255,0.1); margin: 4px 6px; }
            """
        )

        toggle_act = QAction("💬 Buksan / Isara Chat", self)
        toggle_act.triggered.connect(self.clicked.emit)
        menu.addAction(toggle_act)

        listen_act = QAction("🎤 Makinig ngayon", self)
        listen_act.triggered.connect(self.listen_requested.emit)
        menu.addAction(listen_act)

        wake_state = "ON" if self.wake_enabled else "OFF"
        wake_act = QAction(f'👂 "{self.wake_word.title()}": {wake_state}', self)

        def _flip_wake() -> None:
            self.wake_enabled = not self.wake_enabled
            self.wake_toggled.emit(self.wake_enabled)

        wake_act.triggered.connect(_flip_wake)
        menu.addAction(wake_act)

        lock_state = "ON" if self.speaker_lock else "OFF"
        lock_act = QAction(f"🔒 Speaker Lock: {lock_state}", self)

        def _flip_lock() -> None:
            self.speaker_lock = not self.speaker_lock
            self.speaker_lock_toggled.emit(self.speaker_lock)

        lock_act.triggered.connect(_flip_lock)
        menu.addAction(lock_act)

        guest_state = "ON" if self.guest_mode else "OFF"
        guest_act = QAction(f"👥 Guest Mode: {guest_state}", self)

        def _flip_guest() -> None:
            self.guest_mode = not self.guest_mode
            self.guest_mode_toggled.emit(self.guest_mode)

        guest_act.triggered.connect(_flip_guest)
        menu.addAction(guest_act)

        enroll_act = QAction("🎙️ Enroll My Voice (mic/headset)", self)
        enroll_act.triggered.connect(self.enroll_requested.emit)
        menu.addAction(enroll_act)

        boot_state = "ON" if is_autostart_enabled() else "OFF"
        boot_act = QAction(f"🚀 Start with Windows: {boot_state}", self)
        boot_act.triggered.connect(lambda: set_autostart(not is_autostart_enabled()))
        menu.addAction(boot_act)

        color_menu = menu.addMenu("🎨 Kulay ng Orb")
        color_menu.setStyleSheet(menu.styleSheet())
        for label, hx in THEME_COLORS:
            act = QAction(("✓ " if self.theme_color.lower() == hx else "   ") + label, self)
            act.triggered.connect(lambda checked=False, c=hx: self.set_theme_color(c))
            color_menu.addAction(act)

        menu.addSeparator()
        hide_act = QAction("👁️ Itago ang Orb (run in background)", self)
        hide_act.triggered.connect(self.hide_requested.emit)
        menu.addAction(hide_act)

        quit_act = QAction("⏻ Isara si " + self.assistant_name, self)
        quit_act.triggered.connect(self.quit_requested.emit)
        menu.addAction(quit_act)

        menu.exec(global_pos)
