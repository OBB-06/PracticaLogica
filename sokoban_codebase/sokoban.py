# Integrantes: Olaya Baa Bidane, Lorena Camila Tapia Tejeda
# Multiban SAT encoding exercise
# Complete the TODO blocks with Python code and CNF constraints.
# Use the existing variable helpers so that plan decoding works.
# State steps are 0..max_steps, action turns are 0..max_steps-1.
# changes[(row, col)] must contain the candidate actions modifying that cell.
# actions must contain this player's walking and pushing candidates for the turn.

import sys
from collections import defaultdict

from paramita.containers import CnfFormula
from paramita.modelling import DimacsVariablePool
from paramita.solvers import SatSolver

from visualize_sokoban import render_solution

WALL = '#'
PLAYER = '@'
SECOND_PLAYER = '&'
BOX = '$'
BOX_ON_GOAL = '*'
GOAL = '.'
FLOOR = ' '


def cell(pool, row, col, item, step):
    return pool.get_variable('Cell_{:d}_{:d}_{:s}_{:d}'.format(row, col, item, step))


def move_player(pool, row, col, direction, step, player='P'):
    return pool.get_variable(f"move_player_{row}_{col}_{direction}_{step}_{player}")


def move_box(pool, row, col, direction, step, player='P'):
    return pool.get_variable(f"move_box_{row}_{col}_{direction}_{step}_{player}")


def read_sokoban(path):
    cells = []
    with open(path, 'r', encoding='utf-8') as file:
        for line in file:
            cells.append(list(line.rstrip('\n')))

    max_len = max(len(row) for row in cells)
    padded_cells = [row + [' '] * (max_len - len(row)) for row in cells]
    allowed = {WALL, PLAYER, SECOND_PLAYER, BOX, BOX_ON_GOAL, GOAL, FLOOR}
    counts = {PLAYER: 0, SECOND_PLAYER: 0}

    for row in padded_cells:
        for item in row:
            if item not in allowed:
                raise ValueError(f"Unknown board symbol: {item!r}")
            if item in counts:
                counts[item] += 1

    if counts[PLAYER] != 1 or counts[SECOND_PLAYER] != 1:
        raise ValueError("The board must contain exactly one @ and one &.")

    for row in padded_cells:
        print(''.join(row))

    return Sokoban_puzzle(padded_cells, len(padded_cells), max_len)


class Sokoban_puzzle:
    def __init__(self, cells, num_rows=None, num_cols=None):
        self.cells = cells
        self.num_rows = num_rows
        self.num_cols = num_cols


def at_most_one(lits):
    clauses = []
    for i in range(len(lits) - 1):
        for j in range(i + 1, len(lits)):
            v1 = lits[i]
            v2 = lits[j]
            clauses.append([-v1, -v2])
    return clauses


def at_least_one(lits):
    return [list(lits)]


def exactly_one(lits):
    return at_least_one(lits) + at_most_one(lits)


def solve(path, max_steps):

    cnf = CnfFormula()
    pool = DimacsVariablePool()
    sokoban = read_sokoban(path)
   
    players = ('P', 'P2')
    occupants = (*players, 'B', 'F')
    directions = {'UP': (-1, 0), 'DOWN': (1, 0), 'LEFT': (0, -1), 'RIGHT': (0, 1)}

    def traversable(row, col):
        return (0 <= row < sokoban.num_rows and 0 <= col < sokoban.num_cols
                and sokoban.cells[row][col] != WALL)

    # Task 1: Initial and final states.
    for row in range(sokoban.num_rows):
        for col in range(sokoban.num_cols):
            item = sokoban.cells[row][col]
            if item == WALL:
                continue
            #Estado inicial
            if item == PLAYER:
                ocupante = 'P'
            elif item == SECOND_PLAYER:
                ocupante = 'P2'
            elif item == BOX or item == BOX_ON_GOAL:
                ocupante = 'B'
            else:
                ocupante = 'F'
            # Clausula unitaria: obliga a que la variable sea verdadera en el paso 0, es decir, en el estado inicial.
            cnf.add_clause([cell(pool, row, col, ocupante, 0)])
            #Estado final
            # Las metas son las casillas '.' (meta vacía) y '*' (caja ya en meta).
            if item == GOAL or item == BOX_ON_GOAL:
                cnf.add_clause([cell(pool, row, col, 'B', max_steps)])

    # Task 2: Cell occupancy.
    # Cada casilla transitable debe tener exactamente
    # un ocupante en cada estado del juego.

    # Recorremos todos los estados, incluido el inicial.
    for s in range(max_steps + 1):

        # Recorremos las filas y columnas del tablero.
        for row in range(sokoban.num_rows):
            for col in range(sokoban.num_cols):

                # Ignoramos las paredes.
                if sokoban.cells[row][col] == WALL:
                    continue

                # Creamos una lista para guardar las variables
                # de ocupación de la casilla actual.
                variables = []

                # Generamos las cuatro posibilidades de ocupación:
                # jugador 1 (P), jugador 2 (P2), caja (B) o libre (F).
                for item in occupants:
                    variables.append(cell(pool, row, col, item, s))

                # Añadimos las cláusulas que garantizan que
                # exactamente una de las variables sea verdadera.
                cnf.add_clauses(exactly_one(variables))


    # Tasks 2-5: Actions, persistence and conflicts
    for s in range(max_steps):
        changes = defaultdict(list)
        for player in players:
            actions = []

            # Task 3: Walking and pushing actions.
            # Recorremos todas las casillas libres como posible ORIGEN de la acción
            for row in range(sokoban.num_rows):
                for col in range(sokoban.num_cols):
                    if sokoban.cells[row][col] == WALL:
                        continue

                    # Probamos cada dirección
                    for d, (dr, dc) in directions.items():
                        # (r1, c1) es la casilla de DELANTE del origen
                        r1, c1 = row + dr, col + dc
                        if not traversable(r1, c1):
                            continue  # sale del tablero o es pared: no hay acción

                        # ACCIÓN: CAMINAR 
                        w = move_player(pool, row, col, d, s, player)
                        actions.append(w)

                        # Precondiciones (paso s): el jugador está en el origen
                        # y la casilla de delante está libre
                        cnf.add_clause([-w, cell(pool, row, col, player, s)])
                        cnf.add_clause([-w, cell(pool, r1, c1, 'F', s)])

                        # Efectos (paso s+1): el origen queda libre y el
                        # jugador pasa a la casilla de delante
                        cnf.add_clause([-w, cell(pool, row, col, 'F', s + 1)])
                        cnf.add_clause([-w, cell(pool, r1, c1, player, s + 1)])

                        # Apuntamos qué casillas cambia esta acción (para Tareas 4 y 5)
                        changes[(row, col)].append((w, player))
                        changes[(r1, c1)].append((w, player))

                        # ACCIÓN: EMPUJAR 
                        # (r2, c2) es la casilla DETRÁS de la caja
                        r2, c2 = r1 + dr, c1 + dc
                        if not traversable(r2, c2):
                            continue  # la caja no tiene a dónde ir: no se puede empujar

                        b = move_box(pool, r1, c1, d, s, player)
                        actions.append(b)

                        # Precondiciones (paso s): jugador en el origen, caja
                        # delante y casilla libre detrás de la caja
                        cnf.add_clause([-b, cell(pool, row, col, player, s)])
                        cnf.add_clause([-b, cell(pool, r1, c1, 'B', s)])
                        cnf.add_clause([-b, cell(pool, r2, c2, 'F', s)])

                        # Efectos (paso s+1): origen libre, jugador donde estaba
                        # la caja, y la caja una casilla más allá
                        cnf.add_clause([-b, cell(pool, row, col, 'F', s + 1)])
                        cnf.add_clause([-b, cell(pool, r1, c1, player, s + 1)])
                        cnf.add_clause([-b, cell(pool, r2, c2, 'B', s + 1)])

                        # Apuntamos las 3 casillas que cambia
                        changes[(row, col)].append((b, player))
                        changes[(r1, c1)].append((b, player))
                        changes[(r2, c2)].append((b, player))

            # Cada jugador hace exactamente UNA acción por turno
            for clause in exactly_one(actions):
                cnf.add_clause(clause)

    
        # Task 4: Explanatory frame clauses.
        # Una casilla solo puede cambiar de contenido
        # si alguna acción justifica dicho cambio.

        # Recorremos todas las casillas del tablero.
        for row in range(sokoban.num_rows):
            for col in range(sokoban.num_cols):

                # Ignoramos las paredes.
                if sokoban.cells[row][col] == WALL:
                    continue

                # Obtenemos las acciones que pueden modificar
                # el contenido de la casilla actual.
                cell_changes = changes.get((row, col), [])
                # cell_changes guarda parejas (accion, jugador): para las
                # clausulas solo necesitamos las acciones.
                acciones = [accion for accion, jugador in cell_changes]

                # Recorremos los cuatro posibles ocupantes.
                for item in occupants:

                    # Estado actual y estado siguiente.
                    before = cell(pool, row, col, item, s)
                    after = cell(pool, row, col, item, s + 1)

                    # Si un ocupante desaparece, alguna acción
                    # debe justificar su desaparición.
                    cnf.add_clause([-before, after, *acciones])

                    # Si un ocupante aparece, alguna acción
                    # debe justificar su aparición.
                    cnf.add_clause([before, -after, *acciones])

                # Task 5: Conflicting actions from different players.
                for accion1, jugador1 in cell_changes:
                    for accion2, jugador2 in cell_changes:
                        # Solo nos interesan parejas de jugadores distintos
                        if jugador1 == 'P' and jugador2 == 'P2':
                            cnf.add_clause([-accion1, -accion2])

    solver = SatSolver.from_name("Cadical300")
    solver.add_clauses(cnf.clauses())
    has_solution = solver.solve()
    print('Has solution?', has_solution)

    if has_solution:
        true_literals = [
            pool.decode_literal(lit) for lit in solver.model() if lit > 0
        ]
        true_moves = [
            value for value in true_literals
            if value is not None and value.name.startswith('move_')
        ]

        actions = [[''] * len(players) for _ in range(max_steps)]
        for move in true_moves:
            _, _, _, _, direction, step, player = move.name.split('_')
            actions[int(step)][players.index(player)] = direction[0]

        if any(not direction for turn in actions for direction in turn):
            raise RuntimeError(
                "The model is missing an action for a player. "
                "Check the action-count constraints and variable names."
            )

        print(actions)
        render_solution(sokoban.cells, actions)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python sokoban.py INSTANCE TURNS")
    solve(sys.argv[1], int(sys.argv[2]))