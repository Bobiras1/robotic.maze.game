# Setup:
#   pip install pygame

import sys
import math
import random
import time

try:
    import pygame
except Exception as e:
    print("Pygame is not installed or failed to import.")
    print("Install it with: pip install pygame")
    print("Details:", e)
    sys.exit(1)

# ------------ Config ------------
WIDTH, HEIGHT = 960, 640
TILE = 32
GRID_W = max(7, WIDTH // TILE)
GRID_H = max(7, HEIGHT // TILE)
FPS = 60

PHASE_DURATION = 25  # seconds between maze reshuffles
NUM_COINS = max(10, (GRID_W*GRID_H)//20)   # adaptive to grid size
NUM_TERMINALS = 2                          # upgrade terminals per phase

# Colors
BLACK = (15, 15, 20)
DARK = (25, 25, 35)
WALL = (45, 50, 70)
FLOOR = (210, 215, 230)
GOLD = (240, 200, 40)
PLAYER = (70, 170, 255)
TERMINAL = (160, 120, 255)
WHITE = (245, 245, 250)

# ------------ Game State ------------
class Player:
    def __init__(self, x, y):
        self.x = int(x * TILE + TILE // 2)
        self.y = int(y * TILE + TILE // 2)
        self.speed = 150.0    # pixels per second
        self.magnet = 0       # tiles radius
        self.multiplier = 1.0 # points x multiplier
        self.radar = 4        # tiles reveal radius

    @property
    def tile_pos(self):
        return int(self.x // TILE), int(self.y // TILE)

class Shop:
    def __init__(self):
        self.items = [
            {"name":"Speed +30 px/s", "lvl":0, "max":5, "base":25, "scale":1.6},
            {"name":"Magnet +1 tile", "lvl":0, "max":5, "base":20, "scale":1.6},
            {"name":"Multiplier +0.15x", "lvl":0, "max":6, "base":40, "scale":1.7},
            {"name":"Radar +1 tile", "lvl":0, "max":6, "base":15, "scale":1.5},
        ]

    def cost(self, idx):
        it = self.items[idx]
        return int(it["base"] * (it["scale"] ** it["lvl"]))

    def can_buy(self, idx, score):
        it = self.items[idx]
        return it["lvl"] < it["max"] and score >= self.cost(idx)

    def apply(self, idx, player):
        it = self.items[idx]
        if it["name"].startswith("Speed"):
            player.speed += 30.0
        elif it["name"].startswith("Magnet"):
            player.magnet += 1
        elif it["name"].startswith("Multiplier"):
            player.multiplier = round(player.multiplier + 0.15, 2)
        elif it["name"].startswith("Radar"):
            player.radar += 1
        it["lvl"] += 1

# ------------ Maze Generation ------------
def neighbors(x, y):
    for dx, dy in [(1,0),(-1,0),(0,1),(0,-1)]:
        yield x+dx, y+dy

def in_bounds(x, y):
    return 0 <= x < GRID_W and 0 <= y < GRID_H

def gen_maze():
    # 1=wall, 0=floor, 2=terminal, 3=coin
    grid = [[1 for _ in range(GRID_H)] for _ in range(GRID_W)]
    # Ensure odd-sized carve grid by choosing odd starting cell
    ox = random.randrange(1, GRID_W-1, 2)
    oy = random.randrange(1, GRID_H-1, 2)
    grid[ox][oy] = 0
    frontier = []
    def add_frontier(x, y):
        for dx, dy in [(2,0),(-2,0),(0,2),(0,-2)]:
            nx, ny = x+dx, y+dy
            if in_bounds(nx, ny) and grid[nx][ny] == 1:
                frontier.append((nx, ny, x, y))
    add_frontier(ox, oy)
    while frontier:
        idx = random.randrange(len(frontier))
        x, y, px, py = frontier.pop(idx)
        if grid[x][y] == 1:
            grid[x][y] = 0
            wx, wy = (x+px)//2, (y+py)//2
            grid[wx][wy] = 0
            add_frontier(x, y)

    # Borders as walls
    for x in range(GRID_W):
        grid[x][0] = 1
        grid[x][GRID_H-1] = 1
    for y in range(GRID_H):
        grid[0][y] = 1
        grid[GRID_W-1][y] = 1

    # Extra gaps to reduce dead-ends
    holes = (GRID_W*GRID_H)//60
    for _ in range(holes):
        x = random.randrange(1, GRID_W-1)
        y = random.randrange(1, GRID_H-1)
        grid[x][y] = 0

    # Place terminals
    empties = [(x,y) for x in range(GRID_W) for y in range(GRID_H) if grid[x][y] == 0]
    random.shuffle(empties)
    for (x,y) in empties[:NUM_TERMINALS]:
        grid[x][y] = 2

    # Place coins
    empties = [(x,y) for x in range(GRID_W) for y in range(GRID_H) if grid[x][y] == 0]
    random.shuffle(empties)
    for (x,y) in empties[:NUM_COINS]:
        grid[x][y] = 3

    return grid

def find_open_tile(grid):
    for _ in range(5000):
        x = random.randrange(1, GRID_W-1)
        y = random.randrange(1, GRID_H-1)
        if grid[x][y] in (0,2,3):
            return x, y
    for x in range(GRID_W):
        for y in range(GRID_H):
            if grid[x][y] in (0,2,3):
                return x, y
    return 1,1

# ------------ Rendering ------------
def draw_grid(surf, grid, player, reveal=True):
    px, py = player.tile_pos
    for x in range(GRID_W):
        for y in range(GRID_H):
            val = grid[x][y]
            if reveal:
                dist = max(abs(px - x), abs(py - y))
                if dist > player.radar:
                    # dim
                    color = (38, 40, 56) if val == 1 else (58, 62, 80)
                    pygame.draw.rect(surf, color, (x*TILE, y*TILE, TILE, TILE))
                    continue
            if val == 1:
                pygame.draw.rect(surf, (45,50,70), (x*TILE, y*TILE, TILE, TILE))
            else:
                pygame.draw.rect(surf, (210,215,230), (x*TILE, y*TILE, TILE, TILE))
                if val == 2:
                    pygame.draw.circle(surf, (160,120,255), (x*TILE+TILE//2, y*TILE+TILE//2), TILE//3)
                elif val == 3:
                    pygame.draw.circle(surf, (240,200,40), (x*TILE+TILE//2, y*TILE+TILE//2), TILE//4)

    pygame.draw.circle(surf, (70,170,255), (int(player.x), int(player.y)), TILE//3)
    if player.magnet > 0:
        pygame.draw.circle(surf, (100, 160, 220), (int(player.x), int(player.y)), int(player.magnet*TILE), 1)

def draw_ui(screen, font, score, phase, time_left, paused, show_shop, shop, player):
    # Top bar
    bar = pygame.Surface((WIDTH, 36), pygame.SRCALPHA)
    bar.fill((0,0,0,180))
    screen.blit(bar, (0,0))

    t1 = font.render(f"Score: {int(score)}", True, WHITE)
    t2 = font.render(f"Phase: {phase}", True, WHITE)
    t3 = font.render(f"Next change in: {max(0,int(time_left))}s", True, WHITE)
    screen.blit(t1, (10, 8))
    screen.blit(t2, (WIDTH//2 - t2.get_width()//2, 8))
    screen.blit(t3, (WIDTH - t3.get_width() - 10, 8))

    stats = f"SPD {player.speed:.0f}  MAG {player.magnet}  MULT {player.multiplier:.2f}x  RAD {player.radar}"
    t4 = font.render(stats, True, WHITE)
    screen.blit(t4, (10, HEIGHT-28))

    if paused:
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0,0,0,160))
        screen.blit(overlay, (0,0))
        txt = font.render("PAUSED (press P to resume)", True, WHITE)
        screen.blit(txt, (WIDTH//2 - txt.get_width()//2, HEIGHT//2 - 10))

    if show_shop:
        draw_shop(screen, shop, font, score)

def draw_shop(screen, shop, font, score):
    w, h = 520, 260
    x, y = (WIDTH - w)//2, (HEIGHT - h)//2
    panel = pygame.Surface((w, h), pygame.SRCALPHA)
    panel.fill((0,0,0,210))
    pygame.draw.rect(panel, (255,255,255,35), (0,0,w,h), border_radius=16)
    screen.blit(panel, (x,y))

    title = font.render("UPGRADE SHOP  (press B to close)", True, WHITE)
    screen.blit(title, (x + 16, y + 12))

    y_off = 50
    for i, it in enumerate(shop.items, start=1):
        cost = shop.cost(i-1)
        line = f"[{i}] {it['name']}  |  Lvl {it['lvl']}/{it['max']}  |  Cost: {cost}"
        color = WHITE if (it['lvl'] < it['max']) else (180, 180, 200)
        txt = font.render(line, True, color)
        screen.blit(txt, (x + 16, y + y_off))
        y_off += 42

    min_cost = min(shop.cost(i) for i in range(len(shop.items)))
    you = font.render(f"Your Score: {int(score)}", True, (240,200,40) if score>=min_cost else WHITE)
    screen.blit(you, (x + 16, y + h - 40))

# ------------ Collision & Collection ------------
def collide_wall(grid, rect):
    x0 = max(0, rect.left // TILE)
    y0 = max(0, rect.top // TILE)
    x1 = min(GRID_W-1, rect.right // TILE)
    y1 = min(GRID_H-1, rect.bottom // TILE)
    for x in range(int(x0), int(x1)+1):
        for y in range(int(y0), int(y1)+1):
            if grid[x][y] == 1:
                tile_rect = pygame.Rect(x*TILE, y*TILE, TILE, TILE)
                if rect.colliderect(tile_rect):
                    return True
    return False

def try_move(grid, player, dx, dy, dt):
    nx = player.x + dx * dt
    ny = player.y + dy * dt
    r = TILE//3
    rect = pygame.Rect(int(nx - r), int(ny - r), int(r*2), int(r*2))
    if not collide_wall(grid, rect):
        player.x, player.y = nx, ny
    else:
        rect = pygame.Rect(int(player.x + dx*dt - r), int(player.y - r), int(r*2), int(r*2))
        if not collide_wall(grid, rect):
            player.x += dx * dt
        rect = pygame.Rect(int(player.x - r), int(player.y + dy*dt - r), int(r*2), int(r*2))
        if not collide_wall(grid, rect):
            player.y += dy * dt

def collect_coins(grid, player):
    gained = 0
    px, py = int(player.x), int(player.y)
    tx, ty = player.tile_pos
    if in_bounds(tx, ty) and grid[tx][ty] == 3:
        grid[tx][ty] = 0
        gained += 10
    if player.magnet > 0:
        rr = player.magnet * TILE
        x0 = max(0, (px - rr)//TILE)
        x1 = min(GRID_W-1, (px + rr)//TILE)
        y0 = max(0, (py - rr)//TILE)
        y1 = min(GRID_H-1, (py + rr)//TILE)
        for x in range(int(x0), int(x1)+1):
            for y in range(int(y0), int(y1)+1):
                if grid[x][y] == 3:
                    cx, cy = x*TILE+TILE//2, y*TILE+TILE//2
                    if (cx-px)**2 + (cy-py)**2 <= rr*rr:
                        grid[x][y] = 0
                        gained += 10
    return gained

def near_terminal(grid, player):
    x, y = player.tile_pos
    if in_bounds(x,y) and grid[x][y] == 2:
        return True
    for nx, ny in neighbors(x, y):
        if in_bounds(nx, ny) and grid[nx][ny] == 2:
            return True
    return False

# ------------ Main Game ------------
def main():
    try:
        pygame.init()
        screen = pygame.display.set_mode((WIDTH, HEIGHT))
    except Exception as e:
        print("Failed to initialize display:", e)
        print("If you're on macOS and see an 'App is not allowed to receive keystrokes' message, try running from Terminal.")
        sys.exit(1)

    pygame.display.set_caption("Robotic Maze β€” Phases, Points & Upgrades (Safe Mode)")
    clock = pygame.time.Clock()
    # Built-in default font to avoid missing system font issues
    font = pygame.font.Font(None, 20)

    shop = Shop()
    grid = gen_maze()
    sx, sy = find_open_tile(grid)
    player = Player(sx, sy)

    score = 0
    phase = 1
    start_phase_time = time.time()
    show_shop = False
    paused = False

    move_keys = {"left":False, "right":False, "up":False, "down":False}

    running = True
    while running:
        dt = clock.tick(FPS) / 1_000.0  # seconds
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_LEFT, pygame.K_a):
                    move_keys["left"] = True
                elif event.key in (pygame.K_RIGHT, pygame.K_d):
                    move_keys["right"] = True
                elif event.key in (pygame.K_UP, pygame.K_w):
                    move_keys["up"] = True
                elif event.key in (pygame.K_DOWN, pygame.K_s):
                    move_keys["down"] = True
                elif event.key == pygame.K_b:
                    if show_shop:
                        show_shop = False
                    else:
                        if near_terminal(grid, player):
                            show_shop = True
                elif event.key == pygame.K_p:
                    paused = not paused
                elif event.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4):
                    if show_shop:
                        idx = {pygame.K_1:0, pygame.K_2:1, pygame.K_3:2, pygame.K_4:3}[event.key]
                        if shop.can_buy(idx, score):
                            score -= shop.cost(idx)
                            shop.apply(idx, player)
                elif event.key == pygame.K_ESCAPE:
                    running = False
            elif event.type == pygame.KEYUP:
                if event.key in (pygame.K_LEFT, pygame.K_a):
                    move_keys["left"] = False
                elif event.key in (pygame.K_RIGHT, pygame.K_d):
                    move_keys["right"] = False
                elif event.key in (pygame.K_UP, pygame.K_w):
                    move_keys["up"] = False
                elif event.key in (pygame.K_DOWN, pygame.K_s):
                    move_keys["down"] = False

        if paused:
            screen.fill(DARK)
            draw_grid(screen, grid, player, reveal=True)
            time_left = PHASE_DURATION - (time.time() - start_phase_time)
            draw_ui(screen, font, score, phase, time_left, paused, show_shop, shop, player)
            pygame.display.flip()
            continue

        dx = (1 if move_keys["right"] else 0) - (1 if move_keys["left"] else 0)
        dy = (1 if move_keys["down"] else 0) - (1 if move_keys["up"] else 0)
        if dx != 0 and dy != 0:
            inv = 1/math.sqrt(2)
            dx *= inv
            dy *= inv
        try_move(grid, player, dx * player.speed, dy * player.speed, dt)

        gained = collect_coins(grid, player)
        if gained:
            score += int(gained * player.multiplier)

        elapsed = time.time() - start_phase_time
        time_left = PHASE_DURATION - elapsed
        if time_left <= 0:
            phase += 1
            grid = gen_maze()
            tx, ty = player.tile_pos
            if not in_bounds(tx, ty) or grid[tx][ty] == 1:
                tx, ty = find_open_tile(grid)
                player.x, player.y = tx*TILE + TILE//2, ty*TILE + TILE//2
            start_phase_time = time.time()
            show_shop = False

        screen.fill(DARK)
        draw_grid(screen, grid, player, reveal=True)
        draw_ui(screen, font, score, phase, time_left, paused, show_shop, shop, player)

        if near_terminal(grid, player) and not show_shop:
            hint = font.render("Press B to open UPGRADES", True, WHITE)
            screen.blit(hint, (WIDTH//2 - hint.get_width()//2, 40))

        pygame.display.flip()

    pygame.quit()
    sys.exit(0)

if __name__ == "__main__":
    main()
