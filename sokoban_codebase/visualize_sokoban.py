import pygame
import sys
from pathlib import Path
from collections import namedtuple

WALL = '#'
PLAYER = '@'
SECOND_PLAYER = '&'
PLAYER_TARGET = '+'
BOX = '$'
BOX_ON_GOAL = '*'
GOAL = '.'
FLOOR = ' '


State = namedtuple("State", "player boxes second_player", defaults=(None,))

MOVES = {
    "U": (-1, 0),
    "D": (1, 0),
    "L": (0, -1),
    "R": (0, 1),
}


def render_solution(board, solution, theme="default", delay_ms=250):
    board, state, screen, clock, theme = initialize(board, theme)

    actions = list(solution) # copy to pop
    last_move_time = pygame.time.get_ticks()
    n_moves = 0
    draw(screen, board, state, theme, n_moves)

    while actions:
        handle_events()
        now = pygame.time.get_ticks()

        if now - last_move_time >= delay_ms:
            action = actions.pop(0)
            state = apply_turn(board, state, action)
            n_moves += 1
            last_move_time = now

        draw(screen, board, state, theme, n_moves)
        clock.tick(60)

    wait_until_close(clock)

def initialize(board, theme):
    height = len(board)
    width = max(len(row) for row in board)
    board_cpy = [
        row + [' '] * (width - len(row))
        for row in board
    ]

    playerpos = (0, 0)
    second_player = None
    boxes = []
    board = [
        [' ' for _ in range(width)]
        for _ in range(height)
    ]

    for i, row in enumerate(board_cpy):
        for j, cell in enumerate(row):
            if cell == WALL:
                board[i][j] = WALL
            elif cell == PLAYER:
                playerpos = (i,j)
            elif cell == SECOND_PLAYER:
                second_player = (i, j)
            elif cell == PLAYER_TARGET:
                board[i][j] = PLAYER_TARGET
            elif cell == BOX:
                boxes.append((i,j))
            elif cell == BOX_ON_GOAL:
                boxes.append((i,j))
                board[i][j] = GOAL
            elif cell == GOAL:
                board[i][j] = GOAL

    state = State(playerpos, boxes, second_player)

    pygame.init()
    pygame.display.set_mode((1,1)) # needed to load the theme
    theme = load_theme(theme)

    tile_size = theme[WALL].get_width()

    screen = pygame.display.set_mode((width * tile_size, height * tile_size))
    pygame.display.set_caption("Sokoban")

    clock = pygame.time.Clock()

    return board, state, screen, clock, theme


def load_theme(theme):
    theme_dir = Path(__file__).parent / "themes" / theme / "images"
    def load_img(name):
        return pygame.image.load(theme_dir / name).convert()

    floor = load_img("space.png")
    player = load_img("player.png")

    # Create the sprite for the target
    tile_size = floor.get_width()
    second_player = player.copy()
    pygame.draw.circle(
        second_player, (50, 140, 255), (tile_size * 3 // 4, tile_size // 4),
        max(2, tile_size // 8),
    )
    center = tile_size // 2, tile_size // 2
    radius = tile_size // 2
    target = pygame.Surface((tile_size, tile_size))
    target.blit(floor, (0, 0))
    pygame.draw.circle(target, (255, 0, 0), center, radius, width=radius * 1 // 3)
    pygame.draw.circle(target, (255, 0, 0), center, radius // 3)

    return {
        WALL: load_img("wall.png"),
        BOX: load_img("box.png"),
        BOX_ON_GOAL: load_img("box_on_target.png"),
        FLOOR: floor,
        GOAL: load_img("target.png"),
        PLAYER: player,
        SECOND_PLAYER: second_player,
        PLAYER_TARGET: target,
    }

def plan_move(board, players, boxes, origin, direction):
    dr, dc = MOVES[direction]
    row, col = origin
    destination = (row + dr, col + dc)

    def accessible(position):
        r, c = position
        return (
            0 <= r < len(board)
            and 0 <= c < len(board[r])
            and board[r][c] != WALL
            and position not in players
        )

    if not accessible(destination):
        return None
    if destination not in boxes:
        return destination, None

    box_destination = (row + 2 * dr, col + 2 * dc)
    if not accessible(box_destination) or box_destination in boxes:
        return None
    return destination, box_destination


def apply_turn(board, state, directions):
    if isinstance(directions, str):
        directions = (directions,)
    players = (state.player,)
    if state.second_player is not None:
        players += (state.second_player,)
    if len(directions) != len(players):
        raise ValueError("Each player needs one direction per turn.")

    boxes = set(state.boxes)
    touched = set()
    destinations = []
    pushes = {}
    for origin, direction in zip(players, directions):
        move = plan_move(board, players, boxes, origin, direction)
        if move is None:
            return state
        destination, box_destination = move
        changed_cells = {origin, destination}
        if box_destination is not None:
            changed_cells.add(box_destination)
            pushes[destination] = box_destination
        if touched & changed_cells:
            return state
        touched.update(changed_cells)
        destinations.append(destination)

    moved_boxes = [pushes.get(box, box) for box in state.boxes]
    return State(destinations[0], moved_boxes, destinations[1] if len(players) == 2 else None)


def apply_action(board, state, action):
    return apply_turn(board, state, action)


def draw(screen, board, state, theme, n_moves):
    tile_size = theme[WALL].get_width()

    for y, row in enumerate(board):
        for x, cell in enumerate(row):
            screen.blit(theme[cell], (x * tile_size, y * tile_size))

    r, c = state.player
    screen.blit(theme[PLAYER], (c * tile_size, r * tile_size))

    if state.second_player is not None:
        r, c = state.second_player
        screen.blit(theme[SECOND_PLAYER], (c * tile_size, r * tile_size))

    for (r,c) in state.boxes:
        if board[r][c] == GOAL:
            sprite = theme[BOX_ON_GOAL]
        else:
            sprite = theme[BOX]

        screen.blit(sprite, (c * tile_size, r * tile_size))

    font = pygame.font.Font(None, 24)
    move_text = font.render(f"Moves: {n_moves}", True, (255, 255, 255))
    screen.blit(move_text, (10, screen.get_height() - 40))

    pygame.display.flip()

def handle_events():
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()

def wait_until_close(clock):
    while True:
        handle_events()
        clock.tick(30)

def play(board, theme="default", delay_ms=100):
    board, state, screen, clock, theme = initialize(board, theme)

    draw(screen, board, state, theme, 0)

    running = True
    last_move_time = pygame.time.get_ticks()
    n_moves = 0

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

        now = pygame.time.get_ticks()

        if now - last_move_time >= delay_ms:
            keys = pygame.key.get_pressed()
            arrows = ((pygame.K_UP, "U"), (pygame.K_DOWN, "D"),
                      (pygame.K_LEFT, "L"), (pygame.K_RIGHT, "R"))
            wasd = ((pygame.K_w, "U"), (pygame.K_s, "D"),
                    (pygame.K_a, "L"), (pygame.K_d, "R"))
            first = next((direction for key, direction in arrows if keys[key]), None)
            second = next((direction for key, direction in wasd if keys[key]), None)
            if state.second_player is None:
                directions = (first or second,)
            else:
                directions = (first, second)
            if all(directions):
                next_state = apply_turn(board, state, directions)
                if next_state != state:
                    state = next_state
                    n_moves += 1
                last_move_time = now

        draw(screen, board, state, theme, n_moves)

        clock.tick(60)


    pygame.quit()

def read_sokoban(path):
    cells = []
    with open(path, 'r') as f:
        for line in f:
            cells.append(list(line.rstrip('\n')))
    max_len = max(len(lst) for lst in cells)
    padded_cells = [lst + [' '] * (max_len - len(lst)) for lst in cells]
    return padded_cells


if __name__ == "__main__":
    import sys
    board = read_sokoban(sys.argv[1])
    play(board)


