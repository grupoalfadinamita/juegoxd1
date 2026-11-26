# -*- coding: utf-8 -*-
"""
CAZAFANTASMAS - El escape del laboratorio
Nivel 1: "El Bosque Brillante". Nivel 2: "El Pantano Azul" (agua, marea, aire).
Nivel 3: "Las Escaleras del Cielo" (vacios, monstruos, flechas y hacha).

Objetivo: derrota a todos los fantasmas, toma la llave que aparece
y cruza la puerta del fondo del mundo.

Ejecutar:  python main.py
"""
import json
import math
import os
import random
import sys

import pygame

# --------------------------------------------------------------------------
# CONSTANTES
# --------------------------------------------------------------------------
W, H = 960, 540
FPS = 60
TS = 1.68                   # escala del mapa del nivel 3 (imagen 626x335)
TILE_W = int(626 * TS)      # ancho de cada bloque del mapa
TILE_OY = 448 - int(280 * TS)   # el suelo de la imagen (y=280) queda en GROUND_Y
N_TILES = 30
HERO_SCALE = 1.15          # escala del heroe animado (assets/images/hero)
GROUND_Y = 448            # altura del suelo (pies del personaje)
WORLD_W = 5400            # ancho total del mundo abierto
GATE_X = WORLD_W - 420    # posicion de la puerta
BASE = os.path.dirname(os.path.abspath(__file__))
SETTINGS_PATH = os.path.join(BASE, "settings.json")

NAVY = (25, 40, 90)
WHITE = (255, 255, 255)
GOLD = (255, 205, 60)
ORANGE = (255, 140, 40)
RED = (230, 60, 70)
GREEN = (80, 190, 90)
BLUE = (70, 140, 230)
SOFT = (235, 245, 255)

DIFFICULTIES = ["Fácil", "Normal", "Difícil"]
LEVEL_DIFF = {1: 0, 2: 1, 3: 2}     # cada nivel tiene su propia dificultad

# historia que se va contando mientras juegas (x del mundo o "key" al tomar la llave)
STORY = {
    1: [(0, "Un experimento del laboratorio salió mal y los fantasmas escaparon al bosque."),
        (450, "En medio del caos, alguien se llevó a tu esposa, la princesa. Tienes que encontrarla."),
        (1300, "Los fantasmas custodian el camino. Derrótalos con tu espada (J) o con bombas (K)."),
        (2200, "Recoge corazones y bombas: el viaje será largo y peligroso."),
        (3100, "Más adelante hay una torre. Arriba brilla una llave dorada: abre la puerta de escape."),
        (3800, "Sube por las escaleras con W. ¡Pero cuidado! Los fantasmas despertarán al verte con la llave."),
        ("key", "¡Tienes la llave! Corre a la puerta antes de que te alcancen."),
        (4800, "Detrás de esa puerta continúa tu camino hacia la princesa.")],
    2: [(0, "Los fantasmas huyeron al Pantano Azul. La princesa sigue más allá."),
        (1500, "La marea sube y baja. Si el agua te cubre, busca burbujas de aire."),
        ("key", "¡Llave en mano! Sal del pantano antes de quedarte sin aire.")],
    3: [(0, "Es de noche. Entras a la Cueva de Lava: un paso en falso y todo termina."),
        (3000, "Cruza la lava saltando por las plataformas. Los monstruos bloquean el camino: derrótalos."),
        ("key", "¡La llave! Baja y abre la puerta: la princesa está cada vez más cerca.")],
}
DIFF_HP = [6, 5, 4]            # corazones del jugador
DIFF_GHOST_HP = [0, 0, 1]      # vida extra de los fantasmas
# nombre: (archivo, alto, vida, velocidad, comportamiento, mira_izq, puntos)
MONSTERS = {
    "orco": ("m_orco", 100, 5, 1.3, "walk", False, 150),
    "esqueleto": ("m_esqueleto", 92, 3, 1.9, "walk", False, 120),
    "arana": ("m_arana", 80, 3, 1.7, "fly", False, 130),
    "hongo": ("m_hongo", 88, 4, 1.0, "walk", False, 120),
    "slime": ("m_slime", 70, 3, 2.3, "hop", False, 120),
    "lobo": ("m_lobo", 72, 3, 3.1, "walk", True, 140),
    "rocas": ("m_rocas", 84, 4, 1.5, "fly", False, 150),
    "boca": ("m_boca", 80, 6, 0.0, "static", False, 200),
    "totem": ("m_totem", 96, 5, 0.0, "shoot", False, 200),
}


def asset(*p):
    return os.path.join(BASE, "assets", *p)


# --------------------------------------------------------------------------
# TEXTO
# --------------------------------------------------------------------------
_fonts, _texts = {}, {}


def font(size):
    f = _fonts.get(size)
    if f is None:
        f = pygame.font.SysFont("verdana,arial,dejavusans,liberationsans", size, bold=True)
        _fonts[size] = f
    return f


def render_text(s, size, color, outline=None, ow=2):
    key = (s, size, color, outline, ow)
    surf = _texts.get(key)
    if surf is None:
        base = font(size).render(s, True, color)
        if outline:
            w, h = base.get_size()
            surf = pygame.Surface((w + ow * 2, h + ow * 2), pygame.SRCALPHA)
            ol = font(size).render(s, True, outline)
            for dx in range(-ow, ow + 1):
                for dy in range(-ow, ow + 1):
                    if dx or dy:
                        surf.blit(ol, (dx + ow, dy + ow))
            surf.blit(base, (ow, ow))
        else:
            surf = base
        if len(_texts) > 600:
            _texts.clear()
        _texts[key] = surf
    return surf


def draw_text(dst, s, size, color, pos, anchor="center", outline=None, ow=2):
    surf = render_text(s, size, color, outline, ow)
    r = surf.get_rect()
    setattr(r, anchor, pos)
    dst.blit(surf, r)
    return r


def wrap_text(s, size, maxw):
    words, lines, cur = s.split(), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if font(size).size(test)[0] <= maxw:
            cur = test
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


# --------------------------------------------------------------------------
# DIBUJO DE FORMAS (todo en estilo claro y alegre)
# --------------------------------------------------------------------------
def panel(surf, rect, fill=(240, 248, 255, 225), border=(60, 120, 200), radius=18, shadow=True):
    rect = pygame.Rect(rect)
    if shadow:
        sh = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
        pygame.draw.rect(sh, (0, 30, 80, 70), sh.get_rect(), border_radius=radius)
        surf.blit(sh, (rect.x + 4, rect.y + 6))
    p = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(p, fill, p.get_rect(), border_radius=radius)
    surf.blit(p, rect.topleft)
    pygame.draw.rect(surf, border, rect, 3, border_radius=radius)


def button(surf, rect, label, selected, size=26, enabled=True):
    rect = pygame.Rect(rect)
    if selected:
        r = rect.inflate(10, 6)
        pygame.draw.rect(surf, (255, 170, 40), r.move(0, 4), border_radius=16)
        pygame.draw.rect(surf, GOLD, r, border_radius=16)
        pygame.draw.rect(surf, (200, 110, 20), r, 3, border_radius=16)
        draw_text(surf, label, size, NAVY, r.center)
    else:
        pygame.draw.rect(surf, (90, 150, 220), rect.move(0, 4), border_radius=14)
        pygame.draw.rect(surf, (250, 253, 255), rect, border_radius=14)
        pygame.draw.rect(surf, (60, 120, 200), rect, 3, border_radius=14)
        draw_text(surf, label, size, NAVY if enabled else (140, 150, 170), rect.center)


def draw_heart(surf, cx, cy, r, fill=RED, outline=(120, 20, 40)):
    for rr, col in ((r + 2, outline), (r, fill)):
        pygame.draw.circle(surf, col, (int(cx - rr * 0.5), int(cy - rr * 0.25)), int(rr * 0.58))
        pygame.draw.circle(surf, col, (int(cx + rr * 0.5), int(cy - rr * 0.25)), int(rr * 0.58))
        pygame.draw.polygon(surf, col, [(cx - rr * 1.04, cy - rr * 0.02),
                                         (cx + rr * 1.04, cy - rr * 0.02), (cx, cy + rr * 1.05)])
    pygame.draw.circle(surf, (255, 255, 255), (int(cx - r * 0.55), int(cy - r * 0.4)), max(2, r // 6))


def draw_key(surf, cx, cy, scale=1.0, angle=0):
    tmp = pygame.Surface((84, 44), pygame.SRCALPHA)
    gold, dark = (255, 208, 55), (150, 95, 10)
    pygame.draw.rect(tmp, dark, (22, 15, 56, 12), border_radius=4)
    pygame.draw.rect(tmp, gold, (24, 17, 52, 8), border_radius=3)
    for tx in (58, 68):
        pygame.draw.rect(tmp, dark, (tx, 22, 8, 14), border_radius=2)
        pygame.draw.rect(tmp, gold, (tx + 1, 22, 6, 12), border_radius=2)
    pygame.draw.circle(tmp, dark, (17, 21), 16)
    pygame.draw.circle(tmp, gold, (17, 21), 14)
    pygame.draw.circle(tmp, (0, 0, 0, 0), (17, 21), 6)
    pygame.draw.circle(tmp, (255, 245, 170), (12, 15), 3)
    if scale != 1.0 or angle:
        tmp = pygame.transform.rotozoom(tmp, angle, scale)
    surf.blit(tmp, tmp.get_rect(center=(cx, cy)))


def draw_padlock(surf, cx, cy, s=1.0):
    pygame.draw.arc(surf, (90, 90, 100), (cx - 16 * s, cy - 36 * s, 32 * s, 40 * s), 0, math.pi, int(7 * s))
    pygame.draw.rect(surf, (120, 80, 10), (cx - 22 * s, cy - 8 * s, 44 * s, 36 * s), border_radius=6)
    pygame.draw.rect(surf, GOLD, (cx - 20 * s, cy - 6 * s, 40 * s, 32 * s), border_radius=5)
    pygame.draw.circle(surf, (120, 80, 10), (int(cx), int(cy + 8 * s)), int(5 * s))
    pygame.draw.rect(surf, (120, 80, 10), (cx - 2 * s, cy + 8 * s, 4 * s, 10 * s))


def make_seabed(w, h, seed=7):
    """Fondo marino de arena para el nivel 2."""
    rnd = random.Random(seed)
    s = pygame.Surface((w, h))
    px = 4
    for gx in range(0, w, px):
        for gy in range(0, h, px):
            col = rnd.choice([(150, 140, 110), (134, 126, 100), (118, 112, 92), (104, 100, 86)])
            if gy < 12:
                col = rnd.choice([(196, 186, 140), (180, 172, 128), (206, 196, 150)])
            s.fill(col, (gx, gy, px, px))
    s.fill((226, 218, 170), (0, 0, w, 4))
    for gx in range(0, w, 40):                     # algas
        if rnd.random() < 0.5:
            hh = rnd.randint(8, 18)
            s.fill((60, 150, 110), (gx, 0, 4, 4))
            s.fill((70, 170, 120), (gx + 4, 0, 4, 2))
    return s


def make_platform(w, h=30, seed=0, style=1):
    rnd = random.Random(seed)
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    px = 4
    if style == 2:                                  # isla de piedra con musgo
        for gx in range(0, w, px):
            for gy in range(0, h, px):
                if gy < 8:
                    col = rnd.choice([(60, 140, 120), (74, 160, 130), (52, 124, 108)])
                else:
                    col = rnd.choice([(112, 122, 144), (98, 108, 130), (126, 136, 156), (86, 96, 118)])
                s.fill(col, (gx, gy, px, px))
        s.fill((120, 210, 170), (0, 0, w, 4))
        s.fill((60, 68, 92), (0, h - 4, w, 4))
        return s
    if style == 3:                                  # isla del cielo: hierba seca sobre piedra musgosa
        for gx in range(0, w, px):
            for gy in range(0, h, px):
                if gy < 8:
                    col = rnd.choice([(196, 160, 64), (214, 176, 74), (176, 140, 52)])
                else:
                    col = rnd.choice([(96, 116, 98), (84, 104, 88), (110, 128, 108), (70, 88, 76)])
                s.fill(col, (gx, gy, px, px))
        s.fill((236, 200, 100), (0, 0, w, 4))
        s.fill((40, 54, 50), (0, h - 4, w, 4))
        return s
    for gx in range(0, w, px):
        for gy in range(0, h, px):
            if gy < 8:
                col = rnd.choice([(92, 172, 52), (110, 190, 62), (78, 150, 44)])
            else:
                col = rnd.choice([(150, 82, 46), (134, 70, 40), (164, 94, 54), (118, 60, 36)])
            s.fill(col, (gx, gy, px, px))
    for gx in range(0, w, px):
        if rnd.random() < 0.4:
            s.fill((92, 172, 52), (gx, 8, px, 4))
    s.fill((150, 215, 80), (0, 0, w, 4))
    s.fill((90, 45, 28), (0, h - 4, w, 4))
    return s


def make_pit(w, h):
    """Vacio (nivel 3): degradado de cielo entre dos paredes de piedra."""
    s = pygame.Surface((w, h))
    for y in range(h):
        t = y / h
        s.fill((int(255 - 135 * t), int(200 - 50 * t), int(165 + 45 * t)), (0, y, w, 1))
    s.fill((60, 70, 64), (0, 0, 6, h))
    s.fill((60, 70, 64), (w - 6, 0, 6, h))
    return s


def make_axe():
    s = pygame.Surface((64, 64), pygame.SRCALPHA)
    pygame.draw.line(s, (90, 55, 25), (14, 52), (46, 14), 7)
    pygame.draw.line(s, (150, 100, 50), (14, 52), (46, 14), 3)
    pygame.draw.polygon(s, (60, 70, 90), [(30, 4), (60, 14), (56, 40), (38, 26), (36, 12)])
    pygame.draw.polygon(s, (205, 215, 235), [(32, 8), (56, 16), (53, 34), (40, 24)])
    return s


def shadow(surf, x, y, w, alpha=70):
    sh = pygame.Surface((int(w), 14), pygame.SRCALPHA)
    pygame.draw.ellipse(sh, (0, 40, 0, alpha), sh.get_rect())
    surf.blit(sh, (x - w / 2, y - 7))


# --------------------------------------------------------------------------
# ENTIDADES
# --------------------------------------------------------------------------
class Player:
    def __init__(self, x, hp):
        self.x, self.y = x, GROUND_Y
        self.vx = self.vy = 0.0
        self.face = 1
        self.hp = self.maxhp = hp
        self.inv = 0
        self.atk = 0
        self.atk_cd = 0
        self.bombs = 3
        self.has_key = False
        self.on_ground = True
        self.coyote = 0
        self.jump_buf = 0
        self.drop = 0
        self.anim = 0.0
        self.hit_ids = set()
        self.climbing = False
        self.inwater = False
        self.air = 1.0
        self.arrows = 15
        self.arrow_cd = 0
        self.axe = 0
        self.axe_cd = 0
        self.axe_hit = set()
        self.cast = 0
        self.buff = 0
        self.dead_t = None

    @property
    def rect(self):
        return pygame.Rect(self.x - 20, self.y - 82, 40, 82)

    def ladder_at(self, g):
        for l in g.ladders:
            if abs(self.x - l.centerx) < 24 and l.top - 4 <= self.y <= l.bottom + 2:
                return l
        return None

    def _timers(self):
        if self.atk > 0:
            self.atk -= 1
        self.atk_cd = max(0, self.atk_cd - 1)
        self.inv = max(0, self.inv - 1)
        self.arrow_cd = max(0, self.arrow_cd - 1)
        self.axe_cd = max(0, self.axe_cd - 1)
        self.cast = max(0, self.cast - 1)
        self.buff = max(0, self.buff - 1)
        if self.axe > 0:
            self.axe -= 1

    def start_axe(self, g):
        if g.level >= 3 and self.axe_cd == 0:
            self.axe, self.axe_cd = 22, 70
            self.axe_hit = set()
            g.play("golpe")

    def sword_rect(self):
        r = pygame.Rect(0, 0, 120, 96)
        r.top = self.y - 94
        if self.face > 0:
            r.left = self.x + 4
        else:
            r.right = self.x - 4
        return r

    def update(self, g):
        held = g.held
        ax = int(pygame.K_RIGHT in held or pygame.K_d in held) - int(pygame.K_LEFT in held or pygame.K_a in held)
        up = pygame.K_w in held or pygame.K_UP in held
        dn = pygame.K_s in held or pygame.K_DOWN in held
        wl = g.water_y()
        lad = self.ladder_at(g)

        # ---------------- ESCALERAS ----------------
        if not self.climbing and lad:
            if up and self.y > lad.top + 4:
                self.climbing = True
            elif dn and self.on_ground and self.y <= lad.top + 4 and self.y < lad.bottom - 10:
                self.climbing = True
                self.y = lad.top + 8
        if self.climbing and lad is None:
            self.climbing = False
        if self.climbing:
            self.vx = self.vy = 0.0
            self.on_ground = False
            self.x += (lad.centerx - self.x) * 0.35
            if up:
                self.y -= 3.6
                self.anim += 0.3
            elif dn:
                self.y += 3.6
                self.anim += 0.3
            if self.jump_buf:                      # soltarse de un salto
                self.climbing = False
                self.vy = -8.5
                self.vx = ax * 3.5
                self.jump_buf = 0
                g.play("salto")
            elif self.y <= lad.top:
                self.y, self.climbing, self.on_ground = lad.top, False, True
            elif self.y >= lad.bottom:
                self.y, self.climbing, self.on_ground = lad.bottom, False, True
            self._timers()
            return

        # ---------------- AGUA ----------------
        inw = wl is not None and (self.y - 40) > wl
        self.inwater = inw
        target = ax * (3.0 if inw else 4.4)
        k = 0.28 if self.on_ground else (0.1 if inw else 0.14)
        self.vx += (target - self.vx) * k
        if ax:
            self.face = ax
            self.anim += 0.3
        elif abs(self.vx) < 0.1:
            self.vx = 0
        self.x = max(30, min(WORLD_W - 30, self.x + self.vx))

        if dn:
            if self.on_ground and self.y < GROUND_Y - 1 and self.drop == 0:
                self.drop = 14
        self.drop = max(0, self.drop - 1)

        self.coyote = 7 if self.on_ground else max(0, self.coyote - 1)
        self.jump_buf = max(0, self.jump_buf - 1)
        if self.jump_buf:
            if inw:
                # cerca de la superficie: salto fuera del agua; si no, brazada
                self.vy = -12.0 if (self.y - 82) < wl + 14 else -3.8
                self.jump_buf = self.coyote = 0
                self.on_ground = False
                g.play("salto")
            elif self.coyote:
                self.vy = -13.6
                self.coyote = self.jump_buf = 0
                self.on_ground = False
                g.play("salto")

        prev = self.y
        if inw:
            self.vy += 0.14
            if pygame.K_SPACE in held or up:       # nadar hacia arriba
                self.vy -= 0.5
            self.vy = max(-3.8, min(self.vy, 2.4))
        else:
            self.vy = min(self.vy + 0.62, 14)
        self.y += self.vy
        self.on_ground = False
        if self.vy >= 0:
            if self.y >= GROUND_Y and not g.in_pit(self.x):
                self.y, self.vy, self.on_ground = GROUND_Y, 0, True
            elif self.drop == 0:
                for p in g.platforms:
                    if p.left - 14 < self.x < p.right + 14 and prev <= p.top + 3 and self.y >= p.top:
                        self.y, self.vy, self.on_ground = p.top, 0, True
                        break

        # vacios (nivel 3)
        if g.pits and self.y > GROUND_Y + 4:
            for a, b in g.pits:
                if a - 30 < self.x < b + 30:
                    self.x = max(a + 6, min(b - 6, self.x))
        if g.pits and self.y > GROUND_Y + 55 and g.state == "play":
            g.burst(self.x, GROUND_Y + 40, (255, 140, 40), 24)
            self.hp = 0
            g.fell = True
            g.lose()
            return

        # aire (solo nivel 2)
        if wl is not None:
            if self.y - 76 > wl:
                self.air = max(0.0, self.air - 1 / (60 * 8))
                if self.air <= 0 and self.inv == 0:
                    self.hurt(g, self.x)
            else:
                self.air = min(1.0, self.air + 0.025)

        self._timers()

    def start_attack(self, g):
        if self.atk_cd == 0:
            self.atk, self.atk_cd = 16, 22
            self.hit_ids = set()
            g.play("espada")

    def hurt(self, g, from_x):
        if self.inv > 0:
            return
        self.hp -= 1
        self.inv = 80
        self.climbing = False
        self.vy = -7
        self.vx = -6 if from_x > self.x else 6
        g.play("dano")
        g.shake = 10
        g.burst(self.x, self.y - 50, (255, 90, 90), 12)
        if self.hp <= 0:
            g.lose()

    def draw(self, g, cam):
        hero = g.hero
        if hero is None:
            return self.draw_old(g, cam)
        if self.hp > 0 and self.inv > 0 and (self.inv // 4) % 2 == 0:
            return
        moving = (abs(self.vx) > 0.6 and self.on_ground) or self.climbing
        if self.hp <= 0:
            if self.dead_t is None:
                self.dead_t = g.t
            name, idx = "death", (g.t - self.dead_t) // 2
        elif self.axe > 0:
            name, idx = "dash", int((1 - self.axe / 22) * 30)
        elif self.cast > 0:
            name, idx = "range", int((1 - self.cast / 22) * 12)
        elif self.atk > 0:
            name, idx = "attack", 3 + int((1 - self.atk / 16) * 11)
        elif self.buff > 0:
            name, idx = "buff", int((1 - self.buff / 40) * 16)
        elif moving:
            name, idx = "walk", int(self.anim * 1.6)
        else:
            name, idx = "idle", g.t // 2
        a = hero[name]
        n = len(a["r"])
        idx = n - 1 if (name == "death" and idx >= n) else idx % n
        side = "r" if self.face > 0 else "l"
        ax = a["ax"] if self.face > 0 else a["w"] - a["ax"]
        g.screen.blit(a[side][idx], (self.x - cam - ax, self.y - a["fy"]))

    def draw_old(self, g, cam):
        if self.inv > 0 and (self.inv // 4) % 2 == 0:
            return
        img = g.img["heroe"]
        angle = -self.vx * 1.3 * self.face if self.on_ground else -self.vx * 0.8 * self.face
        if self.atk > 0:
            angle += -10 * (self.atk / 16)
        spr = pygame.transform.rotozoom(img, angle, 1.0)
        if self.face < 0:
            spr = pygame.transform.flip(spr, True, False)
        bob = -abs(math.sin(self.anim)) * 4 if self.on_ground and abs(self.vx) > 0.6 else 0
        r = spr.get_rect(midbottom=(self.x - cam, self.y + bob))
        g.screen.blit(spr, r)
        # estela de espada
        if self.atk > 0:
            t = 1 - self.atk / 16
            if 0.2 < t < 0.8:
                arc = pygame.Surface((200, 200), pygame.SRCALPHA)
                a0 = -70 + 150 * (t - 0.2) / 0.6
                for i in range(18):
                    ang = math.radians(a0 - i * 3.2)
                    rad_in, rad_out = 46, 82
                    cx = 100 + self.face * 0
                    x1 = 100 + math.cos(ang) * rad_in * self.face
                    y1 = 100 + math.sin(ang) * rad_in
                    x2 = 100 + math.cos(ang) * rad_out * self.face
                    y2 = 100 + math.sin(ang) * rad_out
                    pygame.draw.line(arc, (255, 255, 255, 230 - i * 12), (x1, y1), (x2, y2), 4)
                g.screen.blit(arc, arc.get_rect(center=(self.x - cam + self.face * 30, self.y - 48)))
        # hachazo giratorio (solo con el heroe antiguo)
        if self.axe > 0:
            t = 1 - self.axe / 22
            th = math.radians(-90 + self.face * 360 * t)
            cx, cy = self.x - cam, self.y - 52
            spr2 = pygame.transform.rotozoom(g.axe_img, -self.face * 360 * t * 1.5, 1.4)
            g.screen.blit(spr2, spr2.get_rect(center=(cx + math.cos(th) * 70, cy + math.sin(th) * 70)))
            pygame.draw.circle(g.screen, (255, 255, 255), (int(cx), int(cy)), 80, 2)


class Ghost:
    SPEED = (1.5, 1.9)
    HP = (2, 3)

    def __init__(self, x, y, kind, extra_hp, idx):
        self.home = (x, y)
        self.x, self.y = x, y
        self.kind = kind
        self.hp = self.HP[kind] + extra_hp
        self.maxhp = self.hp
        self.t = random.random() * 100
        self.flash = 0
        self.kx = 0.0
        self.alive = True
        self.idx = idx
        self.chasing = False

    @property
    def rect(self):
        return pygame.Rect(self.x - 26, self.y - 40, 52, 78)

    def update(self, g):
        self.t += 1
        p = g.player
        dx, dy = p.x - self.x, (p.y - 45) - self.y
        dist = math.hypot(dx, dy)
        self.chasing = dist < (950 if g.alarm else 430)
        if self.chasing and dist > 1:
            sp = self.SPEED[self.kind] * (1.4 if g.alarm else 1.0)
            self.x += dx / dist * sp + math.sin(self.t * 0.1) * 0.5
            self.y += dy / dist * sp * 0.8
        else:
            tx = self.home[0] + math.sin(self.t * 0.012 + self.idx) * 140
            ty = self.home[1] + math.sin(self.t * 0.04) * 20
            self.x += (tx - self.x) * 0.02
            self.y += (ty - self.y) * 0.03
        self.x += self.kx
        self.kx *= 0.88
        self.y = min(self.y, GROUND_Y - 42)
        self.x = max(40, min(WORLD_W - 40, self.x))
        self.flash = max(0, self.flash - 1)

    def hit(self, g, dmg, kx):
        self.hp -= dmg
        self.flash = 9
        self.kx = kx
        g.play("golpe")
        g.burst(self.x, self.y, (255, 255, 255), 8)
        if self.hp <= 0:
            self.die(g)

    def die(self, g):
        self.alive = False
        g.play("fantasma")
        g.burst(self.x, self.y, (255, 255, 255), 26, grav=-0.03)
        g.burst(self.x, self.y, (190, 230, 255), 14, grav=-0.03)
        pts = getattr(self, "pts", 100)
        g.score += pts
        g.last_death = (self.x, self.y)
        g.ftext(self.x, self.y - 40, "+%d" % pts, GOLD)

    def draw(self, g, cam):
        img = g.img["fantasma%d" % (self.kind + 1)]
        bob = math.sin(self.t * 0.07) * 5
        spr = img
        if self.flash:
            spr = img.copy()
            spr.fill((255, 120, 120, 0), special_flags=pygame.BLEND_RGBA_ADD)
        if p_face(self, g) < 0:
            spr = pygame.transform.flip(spr, True, False)
        shadow(g.screen, self.x - cam, GROUND_Y, 50 - min(20, (GROUND_Y - self.y) / 10), 50)
        g.screen.blit(spr, spr.get_rect(center=(self.x - cam, self.y + bob)))
        if self.hp < self.maxhp:
            bw = 44
            x0, y0 = self.x - cam - bw / 2, self.y - 58 + bob
            pygame.draw.rect(g.screen, (40, 50, 90), (x0 - 2, y0 - 2, bw + 4, 9), border_radius=4)
            pygame.draw.rect(g.screen, GREEN, (x0, y0, bw * self.hp / self.maxhp, 5), border_radius=3)


def p_face(gh, g):
    return 1 if g.player.x >= gh.x else -1


class Monster(Ghost):
    """Monstruos del nivel 3. Reusan toda la logica de Ghost (espada, bombas, HUD)."""

    def __init__(self, x, mk, extra_hp, idx, y=None):
        _f, h, hp, sp, beh, left, pts = MONSTERS[mk]
        floor_y = GROUND_Y - h / 2
        if beh != "fly" or y is None:
            y = floor_y
        Ghost.__init__(self, x, y, 0, extra_hp, idx)
        self.mk, self.h, self.w = mk, h, int(h * 0.85)
        self.sp, self.beh, self.left, self.pts = sp, beh, left, pts
        self.hp = self.maxhp = hp + extra_hp
        self.vy = 0.0
        self.cool = random.randint(30, 110)
        self.dirn = 1

    @property
    def rect(self):
        return pygame.Rect(self.x - self.w / 2, self.y - self.h / 2, self.w, self.h)

    def update(self, g):
        self.t += 1
        p = g.player
        dx, dy = p.x - self.x, (p.y - 45) - self.y
        dist = math.hypot(dx, dy)
        self.chasing = dist < (900 if g.alarm else 480)
        sgn = 1 if dx >= 0 else -1
        spd = self.sp * (1.4 if g.alarm else 1.0)
        floor_y = GROUND_Y - self.h / 2
        if self.beh == "fly":
            if self.chasing and dist > 1:
                self.x += dx / dist * spd + math.sin(self.t * 0.1) * 0.6
                self.y += dy / dist * spd * 0.8
            else:
                tx = self.home[0] + math.sin(self.t * 0.012 + self.idx) * 140
                ty = self.home[1] + math.sin(self.t * 0.04) * 25
                self.x += (tx - self.x) * 0.02
                self.y += (ty - self.y) * 0.03
            self.y = max(110, min(self.y, floor_y - 4))
        elif self.beh == "walk":
            if self.chasing:
                nx = self.x + sgn * spd
                self.dirn = sgn
            else:
                tx = self.home[0] + math.sin(self.t * 0.012 + self.idx) * 120
                step = max(-self.sp * 0.6, min(self.sp * 0.6, tx - self.x))
                nx = self.x + step
                self.dirn = 1 if step >= 0 else -1
            if not g.in_pit(nx + 22 * (1 if nx > self.x else -1)):
                self.x = nx
            self.y = floor_y
        elif self.beh == "hop":
            if self.y >= floor_y:
                self.y, self.vy = floor_y, 0.0
                self.cool -= 1
                if self.cool <= 0:
                    self.vy = -9.0 if self.chasing else -5.0
                    self.cool = random.randint(40, 80)
                    self.dirn = sgn if self.chasing else random.choice((-1, 1))
            else:
                nx = self.x + self.dirn * spd * 1.7
                if not g.in_pit(nx + 22 * self.dirn):
                    self.x = nx
            self.vy += 0.5
            self.y = min(floor_y, self.y + self.vy)
        else:                                       # static / shoot
            self.y = floor_y
            if self.beh == "shoot":
                self.cool -= 1
                if self.chasing and self.cool <= 0 and dist < 560:
                    self.cool = 110
                    g.shots.append(Shot(self.x, self.y - self.h * 0.3, p.x, p.y - 45))
                    g.play("espada")
        if self.beh == "fly" or not g.in_pit(self.x + self.kx):
            self.x += self.kx
        self.kx *= 0.88
        self.x = max(40, min(WORLD_W - 40, self.x))
        self.flash = max(0, self.flash - 1)

    def draw(self, g, cam):
        img = g.img["m_" + self.mk]
        bob = math.sin(self.t * 0.07) * 4 if self.beh == "fly" else (
            -abs(math.sin(self.t * 0.2)) * 3 if self.beh == "walk" else 0)
        spr = img
        if self.flash:
            spr = img.copy()
            spr.fill((255, 120, 120, 0), special_flags=pygame.BLEND_RGBA_ADD)
        if (p_face(self, g) > 0) == self.left:
            spr = pygame.transform.flip(spr, True, False)
        if self.beh != "fly":
            shadow(g.screen, self.x - cam, GROUND_Y, 50, 50)
        g.screen.blit(spr, spr.get_rect(center=(self.x - cam, self.y + bob)))
        if self.hp < self.maxhp:
            bw = 44
            x0, y0 = self.x - cam - bw / 2, self.y - self.h / 2 - 12 + bob
            pygame.draw.rect(g.screen, (40, 50, 90), (x0 - 2, y0 - 2, bw + 4, 9), border_radius=4)
            pygame.draw.rect(g.screen, GREEN, (x0, y0, bw * self.hp / self.maxhp, 5), border_radius=3)


class Shot:
    """Bola de energia lanzada por los totems."""

    def __init__(self, x, y, tx, ty):
        d = math.hypot(tx - x, ty - y) or 1
        self.x, self.y = x, y
        self.vx, self.vy = (tx - x) / d * 4.2, (ty - y) / d * 4.2
        self.t = 0

    def update(self, g):
        self.t += 1
        self.x += self.vx
        self.y += self.vy
        p = g.player
        if p.rect.collidepoint(self.x, self.y):
            p.hurt(g, self.x)
            return False
        return self.t < 220 and self.y < GROUND_Y + 10

    def draw(self, g, cam):
        c = (int(self.x - cam), int(self.y))
        pygame.draw.circle(g.screen, (120, 20, 60), c, 9)
        pygame.draw.circle(g.screen, (255, 90, 130), c, 6)
        pygame.draw.circle(g.screen, (255, 230, 240), (c[0] - 2, c[1] - 2), 2)


class Arrow:
    """Flecha del jugador (poder del nivel 3)."""

    def __init__(self, x, y, face):
        self.x, self.y, self.vx, self.t = x, y, face * 12.0, 0

    def update(self, g):
        self.t += 1
        self.x += self.vx
        for gh in g.ghosts:
            if gh.alive and gh.rect.inflate(10, 10).collidepoint(self.x, self.y):
                gh.hit(g, 2, 7 if self.vx > 0 else -7)
                return False
        return self.t < 70

    def draw(self, g, cam):
        x, y, d = self.x - cam, self.y, 1 if self.vx > 0 else -1
        for k in range(1, 6):                       # estela de fuego
            pygame.draw.circle(g.screen, (255, 140 + k * 15, 40), (int(x - d * k * 8), int(y)), max(2, 10 - k * 2))
        pygame.draw.circle(g.screen, (255, 110, 30), (int(x), int(y)), 12)
        pygame.draw.circle(g.screen, (255, 200, 60), (int(x), int(y)), 8)
        pygame.draw.circle(g.screen, (255, 250, 210), (int(x), int(y)), 4)


class Bomb:
    def __init__(self, x, y, face):
        self.x, self.y = x, y
        self.vx, self.vy = face * 6.5, -9.0
        self.t = 0
        self.rot = 0
        self.boom = -1

    def update(self, g):
        if self.boom >= 0:
            self.boom += 1
            return self.boom < 22
        self.t += 1
        self.vy += 0.45
        self.x += self.vx
        self.y += self.vy
        self.rot += 14
        if self.y >= GROUND_Y - 14:
            self.y = GROUND_Y - 14
            self.vy *= -0.35
            self.vx *= 0.6
        hit = any(gh.alive and gh.rect.inflate(20, 20).collidepoint(self.x, self.y) for gh in g.ghosts)
        if self.t > 60 or hit:
            self.explode(g)
        return True

    def explode(self, g):
        self.boom = 0
        g.play("boom")
        g.shake = 16
        g.burst(self.x, self.y, (255, 200, 60), 30)
        g.burst(self.x, self.y, (255, 120, 40), 20)
        for gh in g.ghosts:
            if gh.alive and math.hypot(gh.x - self.x, gh.y - self.y) < 140:
                gh.hit(g, 3, 9 if gh.x > self.x else -9)

    def draw(self, g, cam):
        if self.boom >= 0:
            t = self.boom / 22
            r = int(150 * t)
            s = pygame.Surface((r * 2 + 4, r * 2 + 4), pygame.SRCALPHA)
            pygame.draw.circle(s, (255, 210, 80, int(200 * (1 - t))), (r + 2, r + 2), r)
            pygame.draw.circle(s, (255, 120, 40, int(230 * (1 - t))), (r + 2, r + 2), int(r * 0.7))
            pygame.draw.circle(s, (255, 255, 255, int(255 * (1 - t))), (r + 2, r + 2), int(r * 0.35))
            g.screen.blit(s, s.get_rect(center=(self.x - cam, self.y)))
        else:
            spr = pygame.transform.rotozoom(g.img["bomba_s"], self.rot, 1)
            g.screen.blit(spr, spr.get_rect(center=(self.x - cam, self.y)))


class Rat:
    def __init__(self, x):
        self.x = x
        self.dir = random.choice((-1, 1))
        self.t = random.randint(0, 100)
        self.timer = random.randint(40, 160)

    def update(self, g):
        self.t += 1
        d = self.x - g.player.x
        if abs(d) < 170 and g.player.y > GROUND_Y - 60:
            self.dir = 1 if d > 0 else -1
            sp = 3.2
        else:
            self.timer -= 1
            if self.timer <= 0:
                self.dir = random.choice((-1, 0, 1))
                self.timer = random.randint(40, 160)
            sp = 0.8
        self.x = max(30, min(WORLD_W - 30, self.x + self.dir * sp))

    def draw(self, g, cam):
        spr = g.img["raton"]
        if self.dir > 0:
            spr = pygame.transform.flip(spr, True, False)
        bob = abs(math.sin(self.t * 0.4)) * 3 if self.dir else 0
        shadow(g.screen, self.x - cam, GROUND_Y, 40, 50)
        g.screen.blit(spr, spr.get_rect(midbottom=(self.x - cam, GROUND_Y + 3 - bob)))


# --------------------------------------------------------------------------
# JUEGO
# --------------------------------------------------------------------------
class Game:
    def __init__(self):
        try:
            pygame.mixer.pre_init(22050, -16, 1, 512)
        except Exception:
            pass
        pygame.init()
        self.settings = self.load_settings()
        self.screen = None
        self.apply_display()
        pygame.display.set_caption("Cazafantasmas - El escape del laboratorio")
        self.clock = pygame.time.Clock()
        self.running = True
        self.held = set()
        self.t = 0
        self.sel = 0
        self.soon = 0
        self.level = 1
        self.alarm = False
        self.frames = 0
        self.state = "menu"
        self.audio = False
        self.sfx = {}
        self.load_assets()
        pygame.display.set_caption("Cazafantasmas - El escape del laboratorio" + (" [heroe animado]" if self.hero else " [heroe antiguo]"))
        self.init_audio()
        self.start_level()  # prepara datos para evitar atributos vacios

    # ---------------- ajustes / audio / pantalla ----------------
    def load_settings(self):
        d = {"sonido": True, "volumen": 7, "pantalla_completa": False, "desbloqueado": 1}
        try:
            with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                d.update(json.load(f))
        except Exception:
            pass
        return d

    def save_settings(self):
        try:
            with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
                json.dump(self.settings, f, indent=2)
        except Exception:
            pass

    def apply_display(self):
        flags = pygame.SCALED
        if self.settings["pantalla_completa"]:
            flags |= pygame.FULLSCREEN
        try:
            self.screen = pygame.display.set_mode((W, H), flags)
        except Exception:
            self.screen = pygame.display.set_mode((W, H))

    def init_audio(self):
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(22050, -16, 1, 512)
            for n in ("espada", "golpe", "boom", "dano", "salto", "mover", "fantasma", "item",
                      "llave", "puerta", "no", "victoria", "derrota"):
                self.sfx[n] = pygame.mixer.Sound(asset("sfx", n + ".wav"))
            pygame.mixer.music.load(asset("sfx", "musica.wav"))
            pygame.mixer.music.play(-1)
            self.audio = True
            self.apply_audio()
        except Exception:
            self.audio = False

    def apply_audio(self):
        if not self.audio:
            return
        vol = self.settings["volumen"] / 10.0
        pygame.mixer.music.set_volume(vol * 0.45 if self.settings["sonido"] else 0)

    def play(self, name):
        if self.audio and self.settings["sonido"] and name in self.sfx:
            s = self.sfx[name]
            s.set_volume(self.settings["volumen"] / 10.0)
            s.play()

    # ---------------- imagenes ----------------
    def load_assets(self):
        def img(name, h=None, w=None, smooth=True):
            i = pygame.image.load(asset("images", name)).convert_alpha()
            if h:
                w = int(i.get_width() * h / i.get_height())
            if w and (w, h or 0) != i.get_size():
                h = h or int(i.get_height() * w / i.get_width())
                i = pygame.transform.smoothscale(i, (w, h)) if smooth else pygame.transform.scale(i, (w, h))
            return i

        self.img = {
            "heroe": img("heroe.png", h=96),
            "heroe_big": img("heroe.png", h=250),
            "fantasma1": img("fantasma1.png", h=84),
            "fantasma2": img("fantasma2.png", h=80),
            "fantasma1_big": img("fantasma1.png", h=200),
            "fantasma2_big": img("fantasma2.png", h=190),
            "fantasma1_s": img("fantasma1.png", h=26),
            "bomba": img("bomba.png", h=40),
            "bomba_s": img("bomba.png", h=34),
            "bomba_hud": img("bomba.png", h=28),
            "raton": img("raton.png", w=52),
        }
        for mk, spec in MONSTERS.items():
            self.img["m_" + mk] = img("m_%s.png" % mk, h=spec[1], smooth=False)
        self.axe_img = make_axe()
        self.hero = None
        try:
            with open(asset("images", "hero", "hero.json"), "r", encoding="utf-8") as f:
                meta = json.load(f)
            self.hero = {}
            for name, m in meta.items():
                sheet = pygame.image.load(asset("images", "hero", name + ".png")).convert_alpha()
                fw, fh = int(m["w"] * HERO_SCALE), int(m["h"] * HERO_SCALE)
                fr = []
                for i in range(m["frames"]):
                    sub = sheet.subsurface((i * m["w"], 0, m["w"], m["h"])).copy()
                    fr.append(pygame.transform.smoothscale(sub, (fw, fh)))
                self.hero[name] = {"r": fr, "l": [pygame.transform.flip(x, True, False) for x in fr],
                                   "ax": int(m["anchor_x"] * HERO_SCALE), "fy": int(m["feet_y"] * HERO_SCALE),
                                   "w": fw}
            idle0 = self.hero["idle"]["r"][0]
            self.img["heroe_big"] = pygame.transform.smoothscale(
                idle0, (int(idle0.get_width() * 250 / idle0.get_height()), 250))
            print("[OK] Heroe animado cargado")
        except Exception as ex:
            import traceback
            traceback.print_exc()
            print("[ERROR] No se pudo cargar assets/images/hero:", ex)
            self.hero = None
        pygame.display.set_icon(img("fantasma2.png", h=32))

        bg = pygame.image.load(asset("images", "fondo_nivel1.png")).convert()
        bg = pygame.transform.smoothscale(bg, (int(740 * H / 415), H))
        self.bg = bg
        self.bg_flip = pygame.transform.flip(bg, True, False)
        self.ground_strip = bg.subsurface((0, GROUND_Y - 8, bg.get_width(), H - GROUND_Y + 8)).copy()
        self.ground_strip_flip = pygame.transform.flip(self.ground_strip, True, False)

        try:
            lab = pygame.image.load(asset("images", "fondo_juego.png")).convert()
            lab = pygame.transform.smoothscale(lab, (W, H))
        except Exception:
            lab = pygame.image.load(asset("images", "laboratorio_menu.jpg")).convert()
            lab = pygame.transform.smoothscale(lab, (W, H))
            lab.fill((70, 70, 70), special_flags=pygame.BLEND_RGB_ADD)
        self.lab = lab

        # ---- nivel 2: pantano de agua ----
        bg2 = pygame.image.load(asset("images", "nivel2_fondo.jpg")).convert()
        bg2 = pygame.transform.smoothscale(bg2, (int(581 * H / 335), H))
        bg2_flip = pygame.transform.flip(bg2, True, False)
        seabed = make_seabed(1000, H - GROUND_Y + 8)
        self.world_art = {1: (self.bg, self.bg_flip, self.ground_strip, self.ground_strip_flip),
                          2: (bg2, bg2_flip, seabed, seabed)}
        wt = pygame.image.load(asset("images", "agua_textura.jpg")).convert()
        crop = wt.subsurface((0, 95, 320, 85)).copy()
        self.water_tex = pygame.transform.smoothscale(crop, (W, H))
        self.water_tex.set_alpha(95)
        self.water_tint = pygame.Surface((W, H), pygame.SRCALPHA)
        self.water_tint.fill((20, 100, 190, 70))

        # ---- nivel 3: cielo al atardecer, islas de piedra
        sky = pygame.image.load(asset("images", "fondo_nivel1.png")).convert()
        sw, sh = sky.get_size()
        sky = sky.subsurface((0, 0, sw, int(sh * 0.68))).copy()
        bg3 = pygame.transform.smoothscale(sky, (int(sw * H / (sh * 0.68)), H))
        bg3.fill((255, 205, 165), special_flags=pygame.BLEND_RGB_MULT)
        g3 = make_platform(1000, H - GROUND_Y + 8, 5, 3)
        self.world_art[3] = (bg3, pygame.transform.flip(bg3, True, False), g3, pygame.transform.flip(g3, True, False))

        self.thumb2 = pygame.transform.smoothscale(bg2, (256, 144))
        self.thumb1 = pygame.transform.smoothscale(self.bg, (256, 144))
        m3 = pygame.image.load(asset("images", "mapa_nivel3.png")).convert()
        m3 = pygame.transform.smoothscale(m3, (TILE_W, int(335 * TS)))
        m3.fill((150, 165, 235), special_flags=pygame.BLEND_RGB_MULT)      # de noche
        self.map3 = m3
        self.map3_flip = pygame.transform.flip(m3, True, False)
        self.thumb3 = pygame.transform.smoothscale(m3.subsurface((0, 0, TILE_W, 540)), (256, 144))

    # ---------------- nivel ----------------
    def in_pit(self, x):
        for a, b in self.pits:
            if a < x < b:
                return True
        return False

    def safe_x(self, x):
        while self.in_pit(x - 40) or self.in_pit(x + 40):
            x += 70
        return x

    def start_level(self):
        global WORLD_W, GATE_X
        diff = LEVEL_DIFF[self.level]
        lvl = self.level
        WORLD_W = N_TILES * TILE_W if lvl == 3 else 5400
        GATE_X = ((N_TILES - 1) * TILE_W + 700) if lvl == 3 else WORLD_W - 420
        self.player = Player(160, DIFF_HP[diff])
        kx, ky, self.tower_x = 4262, 112, 3880
        mons, self.pits, self.pit_surf, self.locks = [], [], [], []
        if lvl == 1:
            spec = [(800, 300, 0), (1250, 250, 1), (1650, 330, 0), (2000, 170, 1), (2200, 300, 0),
                    (2550, 260, 1), (2950, 180, 0), (3300, 300, 1), (3550, 240, 0), (3900, 170, 1),
                    (4250, 290, 0), (4650, 230, 1)]
            plat = [(520, 340, 180), (900, 330, 160), (1020, 232, 140), (1400, 350, 200), (1800, 320, 160),
                    (1930, 225, 150), (2300, 340, 200), (2700, 330, 170), (2830, 235, 150), (3200, 345, 200),
                    (3600, 325, 170), (3730, 230, 150), (4500, 330, 180),
                    (3960, 290, 300), (4140, 140, 200)]            # torre de la llave
            self.ladders = [pygame.Rect(3980, 290, 20, GROUND_Y - 290), pygame.Rect(4160, 140, 20, 150)]
            self.pillars = [pygame.Rect(3966, 320, 14, GROUND_Y - 320), pygame.Rect(4240, 320, 14, GROUND_Y - 320),
                            pygame.Rect(4300, 170, 14, 120)]
        elif lvl == 2:
            spec = [(800, 330, 0), (1200, 200, 1), (1650, 300, 0), (2000, 200, 1), (2350, 320, 0),
                    (2700, 230, 1), (3000, 200, 0), (3300, 340, 1), (3650, 220, 0), (3900, 380, 1),
                    (4300, 300, 0), (4700, 260, 1), (4500, 380, 0), (2500, 380, 1)]
            plat = [(480, 330, 170), (820, 300, 150), (1160, 262, 160), (1500, 330, 150), (1850, 292, 170),
                    (2200, 244, 150), (2550, 300, 170), (2900, 262, 160), (3250, 320, 160), (3560, 252, 150),
                    (3960, 290, 300), (4140, 140, 200)]            # torre de la llave
            self.ladders = [pygame.Rect(3980, 290, 20, GROUND_Y - 290), pygame.Rect(4160, 140, 20, 150),
                            pygame.Rect(2910, 262, 20, GROUND_Y - 262)]
            self.pillars = [pygame.Rect(3966, 320, 14, GROUND_Y - 320), pygame.Rect(4240, 320, 14, GROUND_Y - 320),
                            pygame.Rect(4300, 170, 14, 120)]
        else:
            rnd = random.Random(33)
            tw = TILE_W
            kx, ky, self.tower_x = 16 * tw + 690, 118, 16 * tw + 470
            # plataformas pintadas en la imagen que SI se pueden pisar: (x0, x1, y) en pixeles de la imagen
            plat_img = [(300, 382, 240), (153, 205, 235), (118, 232, 170), (232, 281, 177), (40, 118, 181),
                        (342, 395, 175), (332, 435, 97), (437, 558, 173), (583, 626, 210), (503, 603, 112)]
            plat, self.ladders, self.pits, self.pit_surf = [], [], [], []
            ly0, ly1 = int(97 * TS + TILE_OY), int(175 * TS + TILE_OY)
            for i in range(N_TILES):
                for a, b, yy in plat_img:
                    x0, x1 = a * TS, b * TS
                    if i % 2:
                        x0, x1 = tw - x1, tw - x0
                    plat.append((i * tw + int(x0), int(yy * TS + TILE_OY), int(x1 - x0)))
                c = 354 * TS
                if i % 2:
                    c = tw - c
                self.ladders.append(pygame.Rect(i * tw + int(c) - 10, ly0, 20, ly1 - ly0))   # UNA escalera por bloque
                a, b = 440, 705                                                               # lava
                if i % 2:
                    a, b = tw - 705, tw - 440
                self.pits.append((i * tw + a, i * tw + b))
            self.pillars = []
            self.locks = [{"x": 7 * tw, "lo": 0, "hi": 7 * tw, "open": False, "msg": 0},
                          {"x": 14 * tw, "lo": 7 * tw, "hi": 14 * tw, "open": False, "msg": 0},
                          {"x": 23 * tw, "lo": 18 * tw, "hi": 23 * tw, "open": False, "msg": 0},
                          {"x": 29 * tw, "lo": 23 * tw, "hi": 29 * tw, "open": False, "msg": 0}]
            pools = [(500, 7 * tw - 300, 11, ["hongo", "G0", "slime", "esqueleto", "arana", "G1", "lobo", "orco"]),
                     (7 * tw + 300, 14 * tw - 300, 11, ["esqueleto", "rocas", "totem", "lobo", "G1", "orco", "slime", "arana"]),
                     (14 * tw + 300, 18 * tw - 300, 3, ["arana", "rocas", "G1"]),
                     (18 * tw + 300, 23 * tw - 300, 8, ["orco", "lobo", "totem", "G1", "arana", "hongo", "esqueleto"]),
                     (23 * tw + 300, 29 * tw - 300, 11, ["orco", "boca", "esqueleto", "rocas", "lobo", "G1", "totem", "hongo"])]
            zones = [(lo, hi, [pool[j % len(pool)] for j in range(n)]) for lo, hi, n, pool in pools]
            spec = []
            for lo, hi, kinds in zones:
                n = len(kinds)
                for j, kd in enumerate(kinds):
                    x = self.safe_x(lo + (hi - lo) * (j + 0.5) / n)
                    if kd[0] == "G":
                        spec.append((x, rnd.randint(170, 320), int(kd[1])))
                    elif MONSTERS[kd][4] == "fly":
                        mons.append((x, kd, rnd.randint(190, 330)))
                    else:
                        mons.append((x, kd, None))
        self.ghosts = [Ghost(x, y, k, DIFF_GHOST_HP[diff], i) for i, (x, y, k) in enumerate(spec)]
        for j, (x, mk, y) in enumerate(mons):
            self.ghosts.append(Monster(x, mk, DIFF_GHOST_HP[diff], len(spec) + j, y))
        self.total_ghosts = len(self.ghosts)
        self.platforms = [pygame.Rect(x, y, w, 30) for x, y, w in plat]
        self.plat_surf = [make_platform(w, 30, i, lvl) if lvl < 3 else pygame.Surface((w, 30), pygame.SRCALPHA)
                          for i, (x, y, w) in enumerate(plat)]
        self.pickups = []
        for x in ((700, 1500, 2600, 3400, 4300) if lvl < 3 else ()):
            self.pickups.append({"k": "bomba", "x": x, "y": GROUND_Y - 30, "on": True})
        if lvl == 1:
            for x, y in ((1090, 205), (2900, 208), (3800, 203), (2100, GROUND_Y - 30), (4700, GROUND_Y - 30)):
                self.pickups.append({"k": "vida", "x": x, "y": y, "on": True})
            self.rats = [Rat(random.randint(300, WORLD_W - 600)) for _ in range(12)]
        elif lvl == 2:
            for x, y in ((1240, 234), (2275, 216), (3635, 224), (2100, GROUND_Y - 30), (4700, GROUND_Y - 30)):
                self.pickups.append({"k": "vida", "x": x, "y": y, "on": True})
            for x, y in ((900, 380), (1300, 330), (1700, 400), (2100, 370), (2500, 330), (2800, 400),
                         (3100, 360), (3400, 390), (3800, 400), (4400, 380), (4700, 350), (600, 390)):
                self.pickups.append({"k": "burbuja", "x": x, "y": y, "on": True, "t": 0})
            self.rats = []
        else:
            tw = TILE_W
            for i in range(N_TILES):
                if i % 3 == 0:
                    self.pickups.append({"k": "bomba", "x": i * tw + 150, "y": GROUND_Y - 30, "on": True})
                if i % 3 == 1:
                    self.pickups.append({"k": "flecha", "x": i * tw + 850, "y": GROUND_Y - 30, "on": True})
                if i % 4 == 1:
                    self.pickups.append({"k": "vida", "x": i * tw + 950, "y": GROUND_Y - 30, "on": True})
            self.pickups.append({"k": "vida", "x": 16 * tw + 640, "y": 110, "on": True})
            self.pickups.append({"k": "flecha", "x": 16 * tw + 420, "y": 350, "on": True})
            self.rats = []
        self.arrow_list, self.shots, self.fell, self.lock_info = [], [], False, None
        self.story_q, self.story_cur, self.story_t = list(STORY.get(lvl, [])), None, 0
        self.story_off = False
        self.bombs, self.particles, self.texts = [], [], []
        # la llave esta ARRIBA de la torre: hay que trepar las escaleras
        self.key = {"x": kx, "y": ky, "vy": 0.0, "fixed": True}
        self.alarm = False
        self.door = 0.0           # 0 cerrada .. 1 abierta
        self.door_sound = False
        self.door_msg = 0
        self.score = 0
        self.frames = 0
        self.shake = 0
        self.cam = 0.0
        self.hint = 60 * 9
        self.final_time = 0

    def water_y(self):
        """Altura de la superficie del agua (solo nivel 2). La marea sube y baja."""
        if self.level != 2:
            return None
        return 385 + 55 * math.sin(self.frames * 0.0045 + 1.57)

    # ---------------- efectos ----------------
    def burst(self, x, y, color, n, grav=0.2):
        for _ in range(n):
            a = random.random() * math.tau
            s = random.uniform(1.5, 6)
            self.particles.append([x, y, math.cos(a) * s, math.sin(a) * s - 1, random.randint(16, 34),
                                   color, random.randint(3, 6), grav])

    def ftext(self, x, y, s, color):
        self.texts.append([x, y, s, color, 60])

    def go(self, state):
        self.state = state
        self.sel = 0

    def lose(self):
        self.play("derrota")
        self.go("lose")

    # ---------------- entrada ----------------
    def nav(self, e, rects):
        n = len(rects)
        if e.type == pygame.KEYDOWN:
            if e.key in (pygame.K_UP, pygame.K_w):
                self.sel = (self.sel - 1) % n
                self.play("mover")
            elif e.key in (pygame.K_DOWN, pygame.K_s):
                self.sel = (self.sel + 1) % n
                self.play("mover")
            elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                return self.sel
        elif e.type == pygame.MOUSEMOTION:
            for i, r in enumerate(rects):
                if r.collidepoint(e.pos) and self.sel != i:
                    self.sel = i
                    self.play("mover")
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            for i, r in enumerate(rects):
                if r.collidepoint(e.pos):
                    self.sel = i
                    return i
        return None

    def handle_event(self, e):
        if e.type == pygame.QUIT:
            self.running = False
            return
        if e.type == pygame.KEYDOWN:
            self.held.add(e.key)
        elif e.type == pygame.KEYUP:
            self.held.discard(e.key)
        elif e.type == getattr(pygame, "WINDOWFOCUSLOST", -1):
            self.held.clear()
        getattr(self, "ev_" + self.state)(e)

    # --- menu principal
    def menu_rects(self):
        return [pygame.Rect(0, 0, 340, 58).move(W // 2 - 170, 250 + i * 74) for i in range(3)]

    def ev_menu(self, e):
        a = self.nav(e, self.menu_rects())
        if a == 0:
            self.play("item")
            self.go("levels")
            self.sel = 0
        elif a == 1:
            self.play("item")
            self.go("config")
        elif a == 2:
            self.running = False

    # --- seleccion de nivel
    LEVEL_RECTS = [pygame.Rect(35, 120, 280, 330), pygame.Rect(340, 120, 280, 330), pygame.Rect(645, 120, 280, 330)]
    BACK_RECT = pygame.Rect(40, 470, 170, 50)

    def ev_levels(self, e):
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                self.go("menu")
            elif e.key == pygame.K_F9:                       # truco para probar: desbloquea todo
                self.settings["desbloqueado"] = 3
                self.save_settings()
                self.play("item")
            elif e.key in (pygame.K_LEFT, pygame.K_a):
                self.sel = max(0, self.sel - 1)
                self.play("mover")
            elif e.key in (pygame.K_RIGHT, pygame.K_d):
                self.sel = min(2, self.sel + 1)
                self.play("mover")
            elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.pick_level(self.sel)
        elif e.type == pygame.MOUSEMOTION:
            for i, r in enumerate(self.LEVEL_RECTS):
                if r.collidepoint(e.pos):
                    self.sel = i
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.BACK_RECT.collidepoint(e.pos):
                self.go("menu")
            for i, r in enumerate(self.LEVEL_RECTS):
                if r.collidepoint(e.pos):
                    self.sel = i
                    self.pick_level(i)

    def pick_level(self, i):
        if i + 1 > self.settings["desbloqueado"]:
            self.play("no")
            self.soon = 150
            self.lock_n = i
            return
        self.level = i + 1
        self.play("item")
        self.start_level()
        self.go("intro")
        self.intro_t = 0

    # --- historia
    def ev_intro(self, e):
        if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
            self.go("levels")
        elif (e.type == pygame.KEYDOWN and e.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER)) or \
                (e.type == pygame.MOUSEBUTTONDOWN and e.button == 1):
            self.play("item")
            self.state = "play"

    # --- configuracion
    CONFIG_ITEMS = ["Sonido", "Volumen", "Pantalla completa", "Volver"]

    def config_rects(self):
        return [pygame.Rect(200, 150 + i * 62, 560, 50) for i in range(4)]

    def ev_config(self, e):
        rects = self.config_rects()
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                self.go("menu")
                return
            if e.key in (pygame.K_LEFT, pygame.K_a):
                self.config_change(self.sel, -1)
                return
            if e.key in (pygame.K_RIGHT, pygame.K_d):
                self.config_change(self.sel, 1)
                return
        a = self.nav(e, rects)
        if a is not None:
            if e.type == pygame.MOUSEBUTTONDOWN and a == 1:
                bar = pygame.Rect(540, rects[1].y, 200, 50)
                if bar.collidepoint(e.pos):
                    self.settings["volumen"] = max(0, min(10, round((e.pos[0] - bar.x) / 20)))
                    self.apply_audio()
                    self.save_settings()
                    self.play("mover")
                    return
            self.config_change(a, 1, activate=True)

    def config_change(self, i, d, activate=False):
        s = self.settings
        if i == 0:
            s["sonido"] = not s["sonido"]
        elif i == 1:
            s["volumen"] = max(0, min(10, s["volumen"] + (d if not activate else 1)))
            if activate and s["volumen"] == 10 and d == 1:
                pass
        elif i == 2:
            s["pantalla_completa"] = not s["pantalla_completa"]
            self.apply_display()
        elif i == 3:
            self.save_settings()
            self.go("menu")
            return
        self.apply_audio()
        self.save_settings()
        self.play("mover")

    # --- juego
    def ev_play(self, e):
        if e.type == pygame.KEYDOWN:
            k = e.key
            if k == pygame.K_SPACE or (k in (pygame.K_w, pygame.K_UP) and not self.player.ladder_at(self)):
                self.player.jump_buf = 8
            elif k in (pygame.K_j, pygame.K_z):
                self.player.start_attack(self)
            elif k in (pygame.K_k, pygame.K_x):
                self.throw_bomb()
            elif k in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_e):     # siguiente texto de la historia
                if self.story_cur is not None:
                    if self.story_t * 0.9 < len(self.story_cur):
                        self.story_t = len(self.story_cur) / 0.9 + 1
                    else:
                        self.story_cur = None
            elif k == pygame.K_TAB:                                          # omitir la historia
                self.story_off, self.story_cur = True, None
            elif k in (pygame.K_l, pygame.K_c):
                self.shoot_arrow()
            elif k in (pygame.K_i, pygame.K_v):
                self.player.start_axe(self)
            elif k in (pygame.K_ESCAPE, pygame.K_p):
                self.go("pause")
        elif e.type == pygame.KEYUP:
            if e.key in (pygame.K_SPACE, pygame.K_w, pygame.K_UP) and self.player.vy < -4:
                self.player.vy *= 0.5
        elif e.type == pygame.MOUSEBUTTONDOWN:
            if e.button == 1:
                self.player.start_attack(self)
            elif e.button == 3:
                self.throw_bomb()

    def shoot_arrow(self):
        p = self.player
        if self.level < 3 or p.arrow_cd:
            return
        if p.arrows > 0:
            p.arrows -= 1
            p.arrow_cd = 14
            p.cast = 22
            self.arrow_list.append(Arrow(p.x + p.face * 24, p.y - 52, p.face))
            self.play("espada")
        else:
            self.play("no")

    def throw_bomb(self):
        p = self.player
        if p.bombs > 0:
            p.bombs -= 1
            self.bombs.append(Bomb(p.x + p.face * 20, p.y - 60, p.face))
            self.play("espada")
        else:
            self.play("no")

    # --- pausa
    def pause_rects(self):
        return [pygame.Rect(0, 0, 340, 56).move(W // 2 - 170, 200 + i * 72) for i in range(3)]

    def ev_pause(self, e):
        if e.type == pygame.KEYDOWN and e.key in (pygame.K_ESCAPE, pygame.K_p):
            self.state = "play"
            return
        a = self.nav(e, self.pause_rects())
        if a == 0:
            self.state = "play"
        elif a == 1:
            self.start_level()
            self.state = "play"
        elif a == 2:
            self.go("menu")

    # --- fin
    def end_rects(self):
        return [pygame.Rect(0, 0, 340, 56).move(W // 2 - 170, 360 + i * 70) for i in range(2)]

    def ev_win(self, e):
        a = self.nav(e, self.end_rects())
        if a == 0:
            self.start_level()
            self.state = "play"
        elif a == 1:
            self.go("menu")

    ev_lose = ev_win

    # ---------------- actualizacion ----------------
    def update(self):
        self.t += 1
        self.soon = max(0, self.soon - 1)
        if self.state == "play":
            self.update_play()

    def update_play(self):
        p = self.player
        self.frames += 1
        self.hint = max(0, self.hint - 1)
        p.update(self)

        # espada
        if p.atk > 0 and 4 <= 16 - p.atk <= 11:
            sr = p.sword_rect()
            for gh in self.ghosts:
                if gh.alive and gh.idx not in p.hit_ids and sr.colliderect(gh.rect):
                    p.hit_ids.add(gh.idx)
                    gh.hit(self, 1, p.face * 8)

        if p.axe > 0:
            ar = pygame.Rect(p.x - 90 if p.face > 0 else p.x - 260, p.y - 130, 350, 140)
            for gh in self.ghosts:
                if gh.alive and gh.idx not in p.axe_hit and ar.colliderect(gh.rect):
                    p.axe_hit.add(gh.idx)
                    gh.hit(self, 3, 10 if gh.x > p.x else -10)

        for gh in self.ghosts:
            if gh.alive:
                gh.update(self)
                if gh.rect.inflate(-14, -14).colliderect(p.rect):
                    p.hurt(self, gh.x)
        for r in self.rats:
            r.update(self)
        self.bombs = [b for b in self.bombs if b.update(self)]
        self.arrow_list = [a for a in self.arrow_list if a.update(self)]
        self.shots = [sh for sh in self.shots if sh.update(self)]

        # historia narrada
        if not self.story_off:
            if self.story_cur is None and self.story_q:
                trig, txt = self.story_q[0]
                if (p.has_key if trig == "key" else p.x >= trig):
                    self.story_q.pop(0)
                    self.story_cur, self.story_t = txt, 0
            if self.story_cur is not None:
                self.story_t += 1
                if self.story_t > len(self.story_cur) * 1.1 + 300:
                    self.story_cur = None

        # zonas bloqueadas (nivel 3)
        self.lock_info = None
        for lk in self.locks:
            if lk["open"]:
                continue
            left = sum(1 for gh in self.ghosts if gh.alive and lk["lo"] <= gh.home[0] < lk["hi"])
            if left == 0:
                lk["open"] = True
                self.play("puerta")
                self.ftext(lk["x"], GROUND_Y - 120, "¡Camino libre!", GREEN)
                continue
            if p.x >= lk["lo"]:
                self.lock_info = left
            if p.x > lk["x"] - 14:
                p.x, p.vx = lk["x"] - 14, 0.0
            if p.x > lk["x"] - 160:
                lk["msg"] -= 1
                if lk["msg"] <= 0:
                    lk["msg"] = 150
                    self.play("no")
                    self.ftext(lk["x"] - 110, GROUND_Y - 150, "¡Derrota a todos los enemigos!", RED)
            break

        # objetos
        for it in self.pickups:
            if not it["on"] and it["k"] == "burbuja" and self.frames - it["t"] > 900:
                it["on"] = True
            if it["on"] and abs(it["x"] - p.x) < 36 and abs(it["y"] - (p.y - 40)) < 60:
                if it["k"] == "bomba" and p.bombs < 9:
                    p.bombs = min(9, p.bombs + 2)
                elif it["k"] == "vida" and p.hp < p.maxhp:
                    p.hp += 1
                elif it["k"] == "flecha" and p.arrows < 20:
                    p.arrows = min(20, p.arrows + 6)
                elif it["k"] == "burbuja" and p.air < 0.95:
                    p.air = 1.0
                else:
                    continue
                it["on"] = False
                it["t"] = self.frames
                if it["k"] == "vida":
                    p.buff = 40
                self.play("item")
                self.ftext(it["x"], it["y"] - 30, {"bomba": "+2 bombas", "vida": "+1 vida",
                                                   "burbuja": "¡Aire!", "flecha": "+6 fuego"}[it["k"]], GREEN)

        alive = [g for g in self.ghosts if g.alive]
        if self.key and not p.has_key:
            k = self.key
            if not k.get("fixed"):
                k["vy"] += 0.4
                k["y"] += k["vy"]
                if k["y"] >= GROUND_Y - 24:
                    k["y"] = GROUND_Y - 24
                    k["vy"] *= -0.4
            if abs(k["x"] - p.x) < 44 and abs(k["y"] - (p.y - 40)) < 70:
                p.has_key = True
                p.buff = 40
                self.alarm = True
                self.score += 200
                self.shake = 14
                self.play("llave")
                self.ftext(p.x, p.y - 110, "¡Llave obtenida! ¡Huye a la puerta →!", GOLD)
                self.ftext(p.x, p.y - 150, "¡Los fantasmas despertaron!", RED)

        # puerta
        gate = pygame.Rect(GATE_X, GROUND_Y - 210, 150, 210)
        near = abs(p.x - (GATE_X + 75)) < 150
        if p.has_key and near and self.door < 1:
            self.door = min(1.0, self.door + 0.02)
            if not self.door_sound:
                self.door_sound = True
                self.play("puerta")
        if self.door >= 1 and gate.inflate(-40, 0).colliderect(p.rect):
            self.win()
        elif self.door < 1 and gate.colliderect(p.rect):
            self.door_msg = max(self.door_msg, 1)
        if self.door_msg:
            self.door_msg += 1
            if self.door_msg == 2:
                self.play("no")
                msg = "La puerta necesita la llave (sube por las escaleras)"
                self.ftext(GATE_X + 75, GROUND_Y - 230, msg, WHITE)
            if self.door_msg > 90:
                self.door_msg = 0
            p.x = min(p.x, GATE_X - 4) if self.door < 1 else p.x

        # particulas y textos
        for q in self.particles:
            q[0] += q[2]
            q[1] += q[3]
            q[3] += q[7]
            q[4] -= 1
        self.particles = [q for q in self.particles if q[4] > 0]
        for t in self.texts:
            t[1] -= 0.8
            t[4] -= 1
        self.texts = [t for t in self.texts if t[4] > 0]

        # camara
        target = p.x - W * 0.42 + p.face * 70
        target = max(0, min(WORLD_W - W, target))
        self.cam += (target - self.cam) * 0.1
        self.shake = max(0, self.shake - 1)

    def win(self):
        self.final_time = self.frames // FPS
        bonus = max(0, 300 - self.final_time) * 2
        self.score += bonus
        self.bonus = bonus
        if self.level < 3:
            self.settings["desbloqueado"] = max(self.settings["desbloqueado"], self.level + 1)
            self.save_settings()
        self.play("victoria")
        self.go("win")

    # ---------------- dibujo ----------------
    def draw(self):
        getattr(self, "draw_" + self.state)()
        pygame.display.flip()

    def draw_sky_world(self, cam):
        s = self.screen
        if self.level == 3:
            s.fill((8, 10, 24))
            i0 = int(cam // TILE_W)
            for i in range(i0, i0 + 3):
                if 0 <= i < N_TILES:
                    x = i * TILE_W - cam
                    if x < W and x + TILE_W > 0:
                        s.blit(self.map3 if i % 2 == 0 else self.map3_flip, (x, TILE_OY))
            return
        bg, bg_f, gstrip, gstrip_f = self.world_art[self.level]
        bw = bg.get_width()
        off = cam * 0.25 + self.t * 0.15
        i0 = int(off // bw)
        for i in range(i0, i0 + 3):
            x = i * bw - off
            if x < W and x + bw > 0:
                s.blit(bg if i % 2 == 0 else bg_f, (x, 0))
        gw = gstrip.get_width()
        i0 = int(cam // gw)
        for i in range(i0, i0 + 3):
            x = i * gw - cam
            if x < W and x + gw > 0:
                s.blit(gstrip if i % 2 == 0 else gstrip_f, (x, GROUND_Y - 8))
        for (a, b), ps in zip(self.pits, self.pit_surf):
            if a - cam < W and b - cam > 0:
                s.blit(ps, (a - cam, GROUND_Y - 8))

    def draw_menu(self):
        s = self.screen
        s.blit(self.lab, (0, 0))
        bob = math.sin(self.t * 0.05) * 8
        s.blit(self.img["heroe_big"], (70, 250 + bob))
        s.blit(self.img["fantasma1_big"], (780, 90 + math.sin(self.t * 0.04) * 10))
        s.blit(self.img["fantasma2_big"], (690, 270 - math.sin(self.t * 0.05) * 10))
        panel(s, (W // 2 - 300, 22, 600, 150), fill=(245, 250, 255, 215))
        draw_text(s, "CAZAFANTASMAS", 58, GOLD, (W // 2, 78), outline=NAVY, ow=4)
        draw_text(s, "El escape del laboratorio", 24, NAVY, (W // 2, 134))
        panel(s, (W // 2 - 220, 232, 440, 238), fill=(240, 248, 255, 190))
        for i, (r, lab) in enumerate(zip(self.menu_rects(), ["INICIO", "CONFIGURACIÓN", "SALIR"])):
            button(s, r, lab, self.sel == i)
        draw_text(s, "↑ ↓ + Enter  ·  o usa el ratón", 16, NAVY, (W // 2, 505), outline=WHITE, ow=2)

    def draw_levels(self):
        s = self.screen
        s.blit(self.lab, (0, 0))
        draw_text(s, "ELIGE UN NIVEL", 44, GOLD, (W // 2, 62), outline=NAVY, ow=4)
        for i, r in enumerate(self.LEVEL_RECTS):
            sel = self.sel == i
            panel(s, r.inflate(10, 10) if sel else r, fill=(250, 253, 255, 240),
                  border=(255, 170, 40) if sel else (60, 120, 200))
            locked = i + 1 > self.settings["desbloqueado"]
            s.blit((self.thumb1, self.thumb2, self.thumb3)[i], (r.x + 12, r.y + 14))
            if locked:
                veil = pygame.Surface((256, 144), pygame.SRCALPHA)
                veil.fill((20, 25, 50, 190))
                s.blit(veil, (r.x + 12, r.y + 14))
                draw_padlock(s, r.centerx, r.y + 96, 1.4)
            draw_text(s, "NIVEL %d" % (i + 1), 28, NAVY, (r.centerx, r.y + 212))
            draw_text(s, self.LEVEL_NAMES[i + 1], 18, (60, 120, 200), (r.centerx, r.y + 240))
            draw_text(s, "Dificultad: " + DIFFICULTIES[LEVEL_DIFF[i + 1]], 15, (200, 90, 10), (r.centerx, r.y + 262))
            button(s, (r.x + 40, r.y + 278, 200, 42), "BLOQUEADO" if locked else "JUGAR", sel and not locked, 20,
                   enabled=not locked)
        button(s, self.BACK_RECT, "← VOLVER", False, 20)
        if self.soon:
            panel(s, (W // 2 - 230, 466, 460, 54), fill=(255, 245, 210, 240), border=(255, 170, 40))
            draw_text(s, "¡Completa el Nivel %d para desbloquear este nivel!" % getattr(self, "lock_n", 1), 19, NAVY, (W // 2, 493))
        else:
            draw_text(s, "← →  elegir  ·  Enter jugar  ·  Esc volver  ·  Los niveles se desbloquean al pasar el anterior", 16, NAVY, (W // 2, 498), outline=WHITE)

    STORIES = {
        1: ("Un experimento del laboratorio salió mal y los fantasmas escaparon al bosque. "
            "Una llave dorada brilla en lo alto de una torre: sube por las escaleras (W), "
            "tómala y huye hacia la puerta del fondo. ¡Los fantasmas despertarán al verte!"),
        2: ("Los fantasmas huyeron al Pantano Azul. La marea sube y baja: si el agua te cubre, nada "
            "(W / Espacio) y busca burbujas de aire. Trepa la torre, toma la llave dorada y "
            "escapa por la puerta antes de que los fantasmas te atrapen."),
        3: ("Es de noche y los monstruos del laboratorio invadieron la Cueva de Lava. Un paso en falso y caes "
            "a la lava. Derrota a todos los enemigos de cada zona para avanzar, sube la escalera de la torre, "
            "toma la llave y baja a abrir la puerta. Poderes: fuego (L) y dash (I)."),
    }
    LEVEL_NAMES = {1: "El Bosque Brillante", 2: "El Pantano Azul", 3: "La Cueva de Lava"}

    def draw_intro(self):
        s = self.screen
        self.draw_sky_world(0)
        s.blit(self.img["heroe_big"], (60, 215))
        s.blit(self.img["fantasma2_big"], (730, 120 + math.sin(self.t * 0.05) * 10))
        panel(s, (250, 70, 460, 400))
        draw_text(s, "NIVEL %d" % self.level, 36, GOLD, (480, 112), outline=NAVY, ow=3)
        draw_text(s, self.LEVEL_NAMES[self.level], 20, (60, 120, 200), (480, 150))
        self.intro_t = getattr(self, "intro_t", 0) + 1
        shown = self.STORIES[self.level][: int(self.intro_t * 1.6)]
        for i, line in enumerate(wrap_text(shown, 17, 410)):
            draw_text(s, line, 17, NAVY, (270, 188 + i * 25), anchor="midleft")
        draw_text(s, "A/D mover · Espacio saltar · W escaleras", 15, (60, 120, 200), (480, 372))
        draw_text(s, "J / clic izq. espada · K / clic der. bomba", 15, (60, 120, 200), (480, 394))
        if self.level >= 3:
            draw_text(s, "L fuego · I dash · ¡cuidado con la lava!", 15, (200, 90, 10), (480, 416))
        if (self.t // 30) % 2 == 0:
            draw_text(s, "Pulsa Enter para empezar", 20, ORANGE, (480, 450), outline=NAVY, ow=2)

    def draw_config(self):
        s = self.screen
        s.blit(self.lab, (0, 0))
        draw_text(s, "CONFIGURACIÓN", 44, GOLD, (W // 2, 78), outline=NAVY, ow=4)
        panel(s, (170, 124, 620, 290), fill=(240, 248, 255, 215))
        st = self.settings
        vals = ["SÍ" if st["sonido"] else "NO", None, "SÍ" if st["pantalla_completa"] else "NO", ""]
        for i, r in enumerate(self.config_rects()):
            sel = self.sel == i
            label = self.CONFIG_ITEMS[i]
            if i == 3:
                button(s, r.inflate(-300, 0), "VOLVER", sel, 22)
                continue
            button(s, r, "", sel)
            draw_text(s, label, 22, NAVY, (r.x + 24, r.centery), anchor="midleft")
            if i == 1:
                for k in range(10):
                    on = k < st["volumen"]
                    pygame.draw.rect(s, GREEN if on else (200, 210, 225), (r.x + 340 + k * 20, r.y + 14, 16, 22), border_radius=3)
            else:
                draw_text(s, "◀ " + vals[i] + " ▶" if sel else vals[i], 22, (200, 90, 10) if sel else (60, 120, 200),
                          (r.right - 24, r.centery), anchor="midright")
        draw_text(s, "↑ ↓ elegir  ·  ← → cambiar  ·  Esc volver", 16, NAVY, (W // 2, 500), outline=WHITE)

    def draw_world(self):
        s = self.screen
        cam = self.cam
        ox = oy = 0
        if self.shake:
            ox, oy = random.randint(-4, 4), random.randint(-4, 4)
        cam_i = cam + ox
        self.draw_sky_world(cam_i)
        # carteles
        if self.level == 1:
            self.draw_sign(300 - cam_i, "Cuidado con\nlos fantasmas →")
        elif self.level == 2:
            self.draw_sign(300 - cam_i, "¡La marea\nsube y baja!")
        else:
            self.draw_sign(300 - cam_i, "¡Cuidado con la\nlava y monstruos →")
        self.draw_sign(self.tower_x - cam_i, "¡Llave arriba!\nSube las escaleras")
        if self.level < 3:
            self.draw_sign(GATE_X - 160 - cam_i, "¡Puerta de\nescape! →")
        else:
            self.draw_sign(GATE_X + 200 - cam_i, "¡Puerta de\nescape!")
        self.draw_gate(cam_i)
        pil = (110, 70, 35) if self.level == 1 else (86, 96, 118)
        for pr in self.pillars:
            if -50 < pr.x - cam_i < W + 50:
                pygame.draw.rect(s, pil, (pr.x - cam_i, pr.y, pr.w, pr.h))
                pygame.draw.rect(s, (255, 255, 255, 40), (pr.x - cam_i + 3, pr.y, 3, pr.h))
        for lk in self.locks:
            if not lk["open"] and -30 < lk["x"] - cam_i < W + 30:
                bx = lk["x"] - cam_i
                bar = pygame.Surface((16, GROUND_Y - 40), pygame.SRCALPHA)
                bar.fill((255, 80, 120, 110 + int(60 * math.sin(self.t * 0.15))))
                s.blit(bar, (bx - 8, 40))
                pygame.draw.rect(s, (255, 230, 240), (bx - 2, 40, 4, GROUND_Y - 40))
        for p, ps in zip(self.platforms, self.plat_surf):
            if -300 < p.x - cam_i < W + 50:
                s.blit(ps, (p.x - cam_i, p.y))
        if self.level < 3:
            for l in self.ladders:
                self.draw_ladder(l, cam_i)
        for r in self.rats:
            if -80 < r.x - cam_i < W + 80:
                r.draw(self, cam_i)
        for it in self.pickups:
            if it["on"] and -50 < it["x"] - cam_i < W + 50:
                by = it["y"] + math.sin(self.t * 0.08 + it["x"]) * 5
                x = it["x"] - cam_i
                glow = pygame.Surface((70, 70), pygame.SRCALPHA)
                pygame.draw.circle(glow, (255, 255, 200, 90), (35, 35), 30)
                s.blit(glow, glow.get_rect(center=(x, by)))
                if it["k"] == "bomba":
                    s.blit(self.img["bomba"], self.img["bomba"].get_rect(center=(x, by)))
                elif it["k"] == "flecha":
                    pygame.draw.circle(s, (255, 110, 30), (int(x), int(by)), 13)
                    pygame.draw.circle(s, (255, 200, 60), (int(x), int(by)), 9)
                    pygame.draw.circle(s, (255, 250, 210), (int(x), int(by)), 4)
                elif it["k"] == "burbuja":
                    bub = pygame.Surface((44, 44), pygame.SRCALPHA)
                    pygame.draw.circle(bub, (170, 225, 255, 110), (22, 22), 16)
                    pygame.draw.circle(bub, (235, 250, 255, 230), (22, 22), 16, 3)
                    pygame.draw.circle(bub, (255, 255, 255, 230), (16, 15), 4)
                    s.blit(bub, bub.get_rect(center=(x, by)))
                else:
                    draw_heart(s, x, by, 16)
        if self.key and not self.player.has_key:
            k = self.key
            x = k["x"] - cam_i
            ky = k["y"] + math.sin(self.t * 0.07) * 6
            glow = pygame.Surface((120, 120), pygame.SRCALPHA)
            pygame.draw.circle(glow, (255, 240, 140, 110 + int(40 * math.sin(self.t * 0.15))), (60, 60), 52)
            s.blit(glow, glow.get_rect(center=(x, ky)))
            draw_key(s, x, ky, 1.4, math.sin(self.t * 0.08) * 12)
            if (self.t // 8) % 2 == 0:
                pygame.draw.polygon(s, WHITE, [(x - 5, ky - 56), (x + 5, ky - 56), (x, ky - 46)])
        for gh in self.ghosts:
            if gh.alive and -100 < gh.x - cam_i < W + 100:
                gh.draw(self, cam_i)
        self.player.draw(self, cam_i)
        for b in self.bombs:
            b.draw(self, cam_i)
        for a in self.arrow_list:
            a.draw(self, cam_i)
        for sh in self.shots:
            sh.draw(self, cam_i)
        for q in self.particles:
            a = max(0, min(255, int(255 * q[4] / 30)))
            surf = pygame.Surface((q[6] * 2, q[6] * 2), pygame.SRCALPHA)
            pygame.draw.circle(surf, (*q[5], a), (q[6], q[6]), q[6])
            s.blit(surf, (q[0] - cam_i - q[6], q[1] - q[6]))
        if self.level == 2:
            self.draw_water(cam_i)
        for t in self.texts:
            draw_text(s, t[2], 20, t[3], (t[0] - cam_i, t[1]), outline=NAVY, ow=2)
        self.draw_offscreen_arrows(cam_i)

    def draw_ladder(self, l, cam):
        s = self.screen
        x = l.centerx - cam
        if not -40 < x < W + 40:
            return
        rail, rung = (120, 76, 36), (196, 138, 72)
        pygame.draw.rect(s, rail, (x - 10, l.top, 4, l.h))
        pygame.draw.rect(s, rail, (x + 6, l.top, 4, l.h))
        for y in range(int(l.top) + 8, int(l.bottom), 18):
            pygame.draw.rect(s, rung, (x - 9, y, 18, 4), border_radius=1)

    def draw_water(self, cam):
        """Agua del nivel 2: superficie con olas que sube y baja con la marea."""
        s = self.screen
        wl = int(self.water_y())
        if wl >= H:
            return
        area = pygame.Rect(0, wl, W, H - wl)
        s.blit(self.water_tex, (0, wl), area)
        s.blit(self.water_tint, (0, wl), area)
        pts = [(x, wl + math.sin(x * 0.03 + self.t * 0.08 + cam * 0.02) * 3) for x in range(0, W + 20, 20)]
        pygame.draw.lines(s, (210, 240, 255), False, pts, 3)
        for i in range(5):                                   # destellos de luz bajo el agua
            lx = (i * 211 + self.t * 0.6 - cam * 0.3) % (W + 80) - 40
            pygame.draw.line(s, (170, 220, 250), (lx, wl + 6), (lx - 40, min(H, wl + 140)), 1)

    def draw_sign(self, x, text):
        s = self.screen
        if not -150 < x < W + 150:
            return
        pygame.draw.rect(s, (110, 70, 35), (x - 5, GROUND_Y - 70, 10, 74))
        lines = text.split("\n")
        bw = 28 + max(font(15).size(l)[0] for l in lines)
        bh = 16 + 20 * len(lines)
        r = pygame.Rect(x - bw / 2, GROUND_Y - 70 - bh + 14, bw, bh)
        pygame.draw.rect(s, (110, 70, 35), r.inflate(6, 6), border_radius=6)
        pygame.draw.rect(s, (230, 190, 120), r, border_radius=5)
        for i, l in enumerate(lines):
            draw_text(s, l, 15, (90, 50, 20), (r.centerx, r.y + 18 + i * 20))

    def draw_gate(self, cam):
        s = self.screen
        x = GATE_X - cam
        if not -200 < x < W + 100:
            return
        top = GROUND_Y - 210
        # luz detras de la puerta
        light = pygame.Rect(x + 22, top + 30, 106, 180)
        pygame.draw.rect(s, (255, 244, 190), light)
        for i in range(8):
            pygame.draw.rect(s, (255, 255, 235), (light.x + 10 + i * 12, light.y, 6, 180))
        # panel de la puerta (sube al abrirse)
        h = int(180 * (1 - self.door))
        if h > 0:
            pygame.draw.rect(s, (110, 70, 35), (light.x, light.y, 106, h))
            for i in range(4):
                pygame.draw.rect(s, (145, 95, 50), (light.x + 4 + i * 26, light.y + 4, 22, max(0, h - 8)))
            for y in (light.y + 30, light.y + 130):
                if y < light.y + h:
                    pygame.draw.rect(s, (70, 70, 85), (light.x, y, 106, 10))
            if self.door < 0.2:
                draw_padlock(s, light.centerx, light.y + 90, 1.0)
        # marco de piedra
        stone, stone_d = (170, 170, 185), (120, 120, 138)
        pygame.draw.rect(s, stone_d, (x, top + 14, 28, 196))
        pygame.draw.rect(s, stone_d, (x + 122, top + 14, 28, 196))
        pygame.draw.rect(s, stone, (x + 3, top + 14, 22, 196))
        pygame.draw.rect(s, stone, (x + 125, top + 14, 22, 196))
        pygame.draw.rect(s, stone_d, (x - 10, top - 10, 170, 44), border_radius=10)
        pygame.draw.rect(s, stone, (x - 7, top - 7, 164, 38), border_radius=8)
        draw_text(s, "SALIDA", 17, NAVY, (x + 75, top + 12))
        for i in range(0, 196, 28):
            pygame.draw.line(s, stone_d, (x + 3, top + 40 + i), (x + 25, top + 40 + i), 2)
            pygame.draw.line(s, stone_d, (x + 125, top + 40 + i), (x + 147, top + 40 + i), 2)

    def draw_offscreen_arrows(self, cam):
        alive = [g for g in self.ghosts if g.alive]
        if not alive or self.state != "play":
            return
        gh = min(alive, key=lambda g: abs(g.x - self.player.x))
        sx = gh.x - cam
        if -30 < sx < W + 30:
            return
        right = sx > W
        x = W - 46 if right else 46
        y = max(110, min(GROUND_Y - 80, gh.y))
        d = 1 if right else -1
        pygame.draw.polygon(self.screen, (255, 170, 40), [(x + 24 * d, y), (x + 4 * d, y - 16), (x + 4 * d, y + 16)])
        self.screen.blit(self.img["fantasma1_s"], (x - 20 - (0 if right else -4), y - 13))

    def draw_hud(self):
        s = self.screen
        p = self.player
        panel(s, (12, 10, 250, 82), fill=(240, 248, 255, 210), radius=14)
        for i in range(p.maxhp):
            draw_heart(s, 38 + i * 36 if p.maxhp <= 6 else 30 + i * 28, 36, 13,
                       RED if i < p.hp else (205, 212, 226), (120, 20, 40) if i < p.hp else (150, 160, 180))
        s.blit(self.img["bomba_hud"], (22, 56))
        draw_text(s, "x %d" % p.bombs, 20, NAVY, (62, 72), anchor="midleft")
        if p.has_key:
            draw_key(s, 140, 72, 0.7)
        else:
            pygame.draw.rect(s, (205, 212, 226), (118, 60, 48, 24), 2, border_radius=6)
            draw_key(s, 142, 72, 0.5)
            ov = pygame.Surface((48, 24), pygame.SRCALPHA)
            ov.fill((235, 242, 255, 150))
            s.blit(ov, (118, 60))
        left = sum(1 for g in self.ghosts if g.alive)
        panel(s, (W - 232, 10, 220, 82), fill=(240, 248, 255, 210), radius=14)
        s.blit(self.img["fantasma1_s"], (W - 222, 18))
        draw_text(s, ("Enemigos: %d/%d" if self.level >= 3 else "Fantasmas: %d/%d") % (left, self.total_ghosts), 17, NAVY, (W - 190, 32), anchor="midleft")
        draw_text(s, "Puntos: %d" % self.score, 17, NAVY, (W - 222, 58), anchor="midleft")
        draw_text(s, "Tiempo: %d:%02d" % divmod(self.frames // FPS, 60), 15, (60, 120, 200), (W - 222, 78), anchor="midleft")
        # objetivo
        if left:
            obj = "Derrota a los fantasmas (%d restantes)" % left
        elif not p.has_key:
            obj = "¡Toma la llave dorada!"
        else:
            obj = "Cruza la puerta de la derecha →"
        if not p.has_key:
            obj = "Sube la torre y toma la llave dorada"
        else:
            obj = "¡Huye a la puerta de la derecha! →"
        if self.lock_info:
            obj = "¡Zona bloqueada! Quedan %d enemigos" % self.lock_info
        panel(s, (W // 2 - 190, 12, 380, 38), fill=(255, 245, 210, 225), border=(255, 170, 40), radius=12, shadow=False)
        draw_text(s, obj, 17, NAVY, (W // 2, 31))
        # mini-mapa de progreso
        mx, mw = W // 2 - 190, 380
        pygame.draw.rect(s, (255, 255, 255, 200), (mx, 58, mw, 8), border_radius=4)
        pygame.draw.rect(s, (60, 120, 200), (mx, 58, mw, 8), 2, border_radius=4)
        px = mx + mw * p.x / WORLD_W
        pygame.draw.circle(s, ORANGE, (int(px), 62), 6)
        for gh in self.ghosts:
            if gh.alive:
                pygame.draw.circle(s, (255, 255, 255), (int(mx + mw * gh.x / WORLD_W), 62), 3)
                pygame.draw.circle(s, NAVY, (int(mx + mw * gh.x / WORLD_W), 62), 3, 1)
        pygame.draw.rect(s, GOLD, (mx + mw - 6, 55, 6, 14), border_radius=2)
        if self.level == 2:
            panel(s, (12, 98, 250, 52), fill=(225, 242, 255, 215), radius=12, shadow=False)
            draw_text(s, "AIRE", 15, NAVY, (24, 114), anchor="midleft")
            bar = pygame.Rect(72, 104, 180, 20)
            pygame.draw.rect(s, (205, 212, 226), bar, border_radius=6)
            col = (80, 190, 230) if p.air > 0.3 else RED
            if p.air > 0:
                pygame.draw.rect(s, col, (bar.x, bar.y, int(bar.w * p.air), bar.h), border_radius=6)
            pygame.draw.rect(s, (60, 120, 200), bar, 2, border_radius=6)
            falling = math.cos(self.frames * 0.0045 + 1.57) > 0
            draw_text(s, "Marea: " + ("BAJA" if falling else "SUBE"), 15, (60, 120, 200), (24, 138), anchor="midleft")
        if self.story_cur is not None:
            panel(s, (90, H - 156, W - 180, 92), fill=(20, 28, 60, 228), border=GOLD, radius=14, shadow=False)
            shown = int(self.story_t * 0.9)
            for li, line in enumerate(wrap_text(self.story_cur, 18, W - 240)[:3]):
                part = line[:max(0, shown)]
                shown -= len(line) + 1
                if part:
                    draw_text(s, part, 18, WHITE, (110, H - 138 + li * 24), anchor="midleft")
            draw_text(s, "Enter: siguiente  ·  Tab: omitir historia", 13, (170, 190, 230),
                      (W - 108, H - 74), anchor="midright")
        if self.level >= 3:
            panel(s, (12, 98, 250, 52), fill=(255, 240, 215, 215), radius=12, shadow=False)
            draw_text(s, "Fuego: %d  (L)" % p.arrows, 15, NAVY, (24, 114), anchor="midleft")
            ready = p.axe_cd == 0
            draw_text(s, "Dash (I): " + ("LISTA" if ready else "..."), 15, GREEN if ready else (120, 130, 150),
                      (24, 138), anchor="midleft")
        if self.hint:
            hw = 780 if self.level >= 3 else 600
            panel(s, (W // 2 - hw // 2, H - 44, hw, 34), fill=(255, 255, 255, 210), radius=12, shadow=False)
            txt = "A/D mover · Espacio saltar/nadar · W escaleras · J espada · K bomba"
            if self.level >= 3:
                txt += " · L fuego · I dash"
            draw_text(s, txt, 15, NAVY, (W // 2, H - 27))

    def draw_play(self):
        self.draw_world()
        self.draw_hud()

    def draw_pause(self):
        self.draw_world()
        self.draw_hud()
        veil = pygame.Surface((W, H), pygame.SRCALPHA)
        veil.fill((255, 255, 255, 120))
        self.screen.blit(veil, (0, 0))
        draw_text(self.screen, "PAUSA", 52, GOLD, (W // 2, 130), outline=NAVY, ow=4)
        for i, (r, lab) in enumerate(zip(self.pause_rects(), ["CONTINUAR", "REINICIAR NIVEL", "MENÚ PRINCIPAL"])):
            button(self.screen, r, lab, self.sel == i)

    def draw_win(self):
        s = self.screen
        self.draw_world()
        veil = pygame.Surface((W, H), pygame.SRCALPHA)
        veil.fill((255, 250, 220, 150))
        s.blit(veil, (0, 0))
        panel(s, (W // 2 - 280, 60, 560, 290), fill=(255, 255, 255, 235), border=(255, 170, 40))
        draw_text(s, "¡NIVEL %d COMPLETADO!" % self.level, 40, GOLD, (W // 2, 112), outline=NAVY, ow=4)
        draw_text(s, {1: "¡Has escapado del bosque!", 2: "¡Has escapado del pantano!", 3: "¡Has escapado de la cueva!"}[self.level], 22, NAVY, (W // 2, 160))
        draw_text(s, "Puntos: %d   (bonus de tiempo: +%d)" % (self.score, getattr(self, "bonus", 0)), 20, NAVY, (W // 2, 206))
        draw_text(s, "Tiempo: %d:%02d" % divmod(self.final_time, 60), 20, NAVY, (W // 2, 238))
        for i in range(3):
            pygame.draw.polygon(s, GOLD, self.star(W // 2 - 70 + i * 70, 290, 26))
        draw_text(s, {1: "¡Nivel 2 desbloqueado: elígelo en el menú!", 2: "¡Nivel 3 desbloqueado: elígelo en el menú!",
                   3: "Nivel 4 y 5 (el dragón y la princesa): ¡próximamente!"}[self.level],
                  18, (200, 90, 10), (W // 2, 332))
        for i, (r, lab) in enumerate(zip(self.end_rects(), ["JUGAR DE NUEVO", "MENÚ PRINCIPAL"])):
            button(s, r, lab, self.sel == i)

    @staticmethod
    def star(cx, cy, r):
        pts = []
        for i in range(10):
            a = -math.pi / 2 + i * math.pi / 5
            rr = r if i % 2 == 0 else r * 0.45
            pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
        return pts

    def draw_lose(self):
        s = self.screen
        self.draw_world()
        veil = pygame.Surface((W, H), pygame.SRCALPHA)
        veil.fill((255, 235, 235, 150))
        s.blit(veil, (0, 0))
        panel(s, (W // 2 - 260, 90, 520, 240), fill=(255, 255, 255, 235), border=RED)
        draw_text(s, "¡Caíste a la lava!" if self.fell else "¡Los fantasmas te atraparon!", 30, RED, (W // 2, 150), outline=WHITE, ow=2)
        draw_text(s, "Inténtalo de nuevo, cazador.", 22, NAVY, (W // 2, 200))
        left = sum(1 for g in self.ghosts if g.alive)
        draw_text(s, "Fantasmas restantes: %d" % left, 20, NAVY, (W // 2, 250))
        for i, (r, lab) in enumerate(zip(self.end_rects(), ["REINTENTAR", "MENÚ PRINCIPAL"])):
            button(s, r, lab, self.sel == i)

    # ---------------- bucle ----------------
    def run(self):
        while self.running:
            for e in pygame.event.get():
                self.handle_event(e)
            self.update()
            self.draw()
            self.clock.tick(FPS)
        self.save_settings()
        pygame.quit()
        sys.exit()


if __name__ == "__main__":
    Game().run()
