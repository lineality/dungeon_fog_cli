"""
dungeon_halls_map.py — v2

Generates a 2D ASCII dungeon / maze map suitable for tabletop RPG use,
roguelike prototyping, or procedural-content experiments.

Design notes
------------
- Walls are *thick* (parameterized via `wall_thickness`) so that doors
  can sit IN a wall cell rather than only between two corridor cells.
- A door candidate is a wall cell with exactly ONE corridor neighbor
  (in the 4-cardinal sense), AND the cell directly OPPOSITE that
  corridor is also a wall. Conceptually: the corridor approaches the
  door from one side, and a wall (which a future room could occupy)
  lies on the other side.
"""

import random
from collections import deque

# not recommended
def terse_dungeonhallmap(
    width=20,
    height=20,
    random_seed=None,
    wall_thickness=2,      # NEW: walls are this many cells thick
    loopiness=0.12,        # 0 = perfect maze; >0 adds loops
    door_density=0.30,     # fraction of eligible wall-cells that become doors
    min_door_spacing=4,    # Manhattan distance between doors
    special_room_count=3,  # doors upgraded to 'O'
    algorithm='dfs',       # 'dfs' or 'prim'
    corridor_char='.',
    wall_char='#',
    door_char='O',
    special_char='X',      # maybe traps, whatever GM/DM wants
    start_char='P',        # Party You Are Here
    end_char='S',          # Stairs (down)
):
    rng = random.Random(random_seed)
    WT = max(1, wall_thickness)
    CT = 1
    P  = WT + CT                       # cell pitch
    cw = max(2, (width  - WT) // P)
    ch = max(2, (height - WT) // P)
    W  = cw * P + WT
    H  = ch * P + WT

    g = [[wall_char] * W for _ in range(H)]
    visited = [[False] * cw for _ in range(ch)]

    def cpos(cr, cc):                  # cell -> grid corridor cell
        return WT + cr * P, WT + cc * P

    def carve_cell(cr, cc):
        r, c = cpos(cr, cc); g[r][c] = corridor_char

    def carve_between(cr, cc, nr, nc): # carve corridor + wall-gap between two cells
        r1, c1 = cpos(cr, cc)
        r2, c2 = cpos(nr, nc)
        if r1 == r2:
            for c in range(min(c1, c2), max(c1, c2) + 1):
                g[r1][c] = corridor_char
        else:
            for r in range(min(r1, r2), max(r1, r2) + 1):
                g[r][c1] = corridor_char

    # ---------- carve maze ----------
    if algorithm == 'dfs':
        sr, sc = rng.randrange(ch), rng.randrange(cw)
        visited[sr][sc] = True; carve_cell(sr, sc)
        stack = [(sr, sc)]
        while stack:
            cr, cc = stack[-1]
            nbrs = [(cr+dr, cc+dc) for dr, dc in ((-1,0),(1,0),(0,-1),(0,1))
                    if 0 <= cr+dr < ch and 0 <= cc+dc < cw
                    and not visited[cr+dr][cc+dc]]
            if not nbrs:
                stack.pop(); continue
            nr, nc = rng.choice(nbrs)
            visited[nr][nc] = True
            carve_between(cr, cc, nr, nc)
            stack.append((nr, nc))

    elif algorithm == 'prim':
        sr, sc = rng.randrange(ch), rng.randrange(cw)
        visited[sr][sc] = True; carve_cell(sr, sc)
        frontier = []
        def push(cr, cc):
            for dr, dc in ((-1,0),(1,0),(0,-1),(0,1)):
                nr, nc = cr+dr, cc+dc
                if 0 <= nr < ch and 0 <= nc < cw and not visited[nr][nc]:
                    frontier.append((nr, nc, cr, cc))
        push(sr, sc)
        while frontier:
            i = rng.randrange(len(frontier))
            nr, nc, fr, fc = frontier.pop(i)
            if visited[nr][nc]: continue
            visited[nr][nc] = True
            carve_between(fr, fc, nr, nc)
            push(nr, nc)
    else:
        raise ValueError(f"unknown algorithm: {algorithm}")

    # ---------- braiding (loops) ----------
    if loopiness > 0:
        cells = [(cr, cc) for cr in range(ch) for cc in range(cw)]
        rng.shuffle(cells)
        for cr, cc in cells:
            for dr, dc in ((1, 0), (0, 1)):
                nr, nc = cr+dr, cc+dc
                if not (0 <= nr < ch and 0 <= nc < cw): continue
                r1, c1 = cpos(cr, cc); r2, c2 = cpos(nr, nc)
                mr, mc = (r1+r2)//2, (c1+c2)//2
                if g[mr][mc] == wall_char and rng.random() < loopiness:
                    carve_between(cr, cc, nr, nc)

    # ---------- start / end (graph diameter) ----------
    def bfs_far(src):
        dist = {src: 0}; q = deque([src]); far = src
        while q:
            r, c = q.popleft()
            if dist[(r, c)] > dist[far]: far = (r, c)
            for dr, dc in ((-1,0),(1,0),(0,-1),(0,1)):
                nr, nc = r+dr, c+dc
                if (0 <= nr < H and 0 <= nc < W
                        and g[nr][nc] == corridor_char
                        and (nr, nc) not in dist):
                    dist[(nr, nc)] = dist[(r, c)] + 1
                    q.append((nr, nc))
        return far

    src = next((r, c) for r in range(H) for c in range(W)
               if g[r][c] == corridor_char)
    a = bfs_far(src); b = bfs_far(a)

    # ---------- doors ----------
    # eligible = wall cell with exactly ONE corridor neighbor (4-dir),
    # and the cell on the OPPOSITE side is also wall (so a room can lie beyond).
    eligible = []
    for r in range(1, H - 1):
        for c in range(1, W - 1):
            if g[r][c] != wall_char: continue
            corr_dirs = [(dr, dc) for dr, dc in ((-1,0),(1,0),(0,-1),(0,1))
                         if g[r+dr][c+dc] == corridor_char]
            if len(corr_dirs) != 1: continue
            dr, dc = corr_dirs[0]
            orr, occ = r - dr, c - dc
            if g[orr][occ] != wall_char: continue
            eligible.append((r, c))

    rng.shuffle(eligible)
    placed = []
    target = int(len(eligible) * door_density)
    for r, c in eligible:
        if len(placed) >= target: break
        if any(abs(pr-r) + abs(pc-c) < min_door_spacing for pr, pc in placed):
            continue
        g[r][c] = door_char
        placed.append((r, c))

    rng.shuffle(placed)
    for r, c in placed[:special_room_count]:
        g[r][c] = special_char

    g[a[0]][a[1]] = start_char
    g[b[0]][b[1]] = end_char

    return [''.join(row) for row in g]


def dungeon_halls_map(
    width=20,
    height=20,
    random_seed=None,
    wall_thickness=2,       # walls are this many cells thick
    loopiness=0.12,         # 0 = perfect maze; >0 adds loops (braiding)
    door_density=0.30,      # fraction of eligible wall-cells that become doors
    min_door_spacing=4,     # Manhattan distance enforced between doors
    special_room_count=3,   # number of doors upgraded to `special_char`
    algorithm='dfs',        # maze carving algorithm: 'dfs' or 'prim'
    corridor_char='.',
    wall_char='#',
    door_char='O',
    special_char='X',       # e.g. traps, treasure, GM/DM-defined feature
    start_char='P',         # Party / "You Are Here"
    end_char='S',           # Stairs (down)
):
    """
    Generate a procedurally-carved dungeon-corridor map and return it as
    a list of single-line strings (one string per grid row).

    Parameters
    ----------
    width : int
        Requested overall grid width in characters. The actual returned
        width may be slightly smaller because the layout snaps to whole
        corridor-cell + wall-thickness "pitches"; see Returns.
    height : int
        Requested overall grid height in characters. Same snapping
        caveat as `width`.
    random_seed : int | None
        Seed for the local `random.Random` instance. `None` produces a
        nondeterministic map; any integer produces a reproducible map.
    wall_thickness : int
        Number of cells of wall between adjacent corridor cells. Must
        be >= 1; values < 1 are clamped up to 1. Thicker walls leave
        room for doors to sit "inside" the wall rather than only at a
        corridor-to-corridor boundary.
    loopiness : float
        Braiding factor in [0.0, 1.0+]. A perfect maze (the default
        carve output) has exactly one path between any two cells. After
        carving, each interior wall-segment between two corridor cells
        is removed with probability `loopiness`, introducing loops /
        alternate routes. 0.0 keeps a perfect maze; ~0.1–0.2 yields a
        comfortably loopy dungeon; 1.0 collapses most of the maze into
        an open hall.
    door_density : float
        Fraction in [0.0, 1.0] of *eligible* wall cells that will be
        turned into doors. Eligibility is described in the module
        docstring.
    min_door_spacing : int
        Minimum Manhattan distance enforced between any two placed
        doors. Prevents door clusters.
    special_room_count : int
        Number of already-placed doors that will be re-tagged as
        `special_char` (e.g. trapped door, secret room, vault).
    algorithm : str
        Maze carving algorithm. One of:
          - 'dfs'  : recursive-backtracker / depth-first search; tends
                     to produce long winding corridors.
          - 'prim' : randomized Prim's; tends to produce a more uniform
                     branchy texture.
    corridor_char, wall_char, door_char, special_char, start_char, end_char : str
        Single-character glyphs used to render each tile type.

    Returns
    -------
    list[str]
        A list of strings, one string per row of the generated map.
        All rows have the same length. To render as a single block:

            generated_map_rows_list = dungeon_halls_map(...)
            generated_map_string = '\\n'.join(generated_map_rows_list)
            print(generated_map_string)

        Tile glyph legend (defaults shown):
            '#' wall_char       : impassable wall
            '.' corridor_char   : walkable corridor / floor
            'O' door_char       : door embedded in a wall
            'X' special_char    : "special" door (trap/secret/etc.)
            'P' start_char      : start position (party marker)
            'S' end_char        : end position (stairs down)

        The start ('P') and end ('S') tiles are placed at the two
        endpoints of an approximate graph diameter (longest shortest
        path) of the corridor network, so the player has a meaningful
        traversal distance.

    Raises
    ------
    ValueError
        If `algorithm` is neither 'dfs' nor 'prim'.

    Notes
    -----
    - The dimensions of the returned grid are
          actual_width  = corridor_grid_columns * cell_pitch + wall_thickness
          actual_height = corridor_grid_rows    * cell_pitch + wall_thickness
      where  cell_pitch = wall_thickness + 1  (one corridor cell + wall).
      `actual_width` may be <= `width` (and similarly for height) due to
      this snapping.
    - This function is pure with respect to the supplied `random_seed`:
      the same seed + same parameters always yields the same map.
    """

    # ------------------------------------------------------------------
    # Random number generator local to this call (does not disturb the
    # global `random` module state).
    # ------------------------------------------------------------------
    random_number_generator = random.Random(random_seed)

    # ------------------------------------------------------------------
    # Geometry setup.
    #
    # The grid is conceptually a lattice of "corridor cells" separated
    # by walls. Each corridor cell is `corridor_thickness_cells` wide
    # (always 1 here) and adjacent corridor cells are separated by
    # `wall_thickness_cells` of wall.
    #
    # `cell_pitch` is the stride from one corridor cell to the next:
    #     wall | corridor | wall | corridor | wall | ...
    # ------------------------------------------------------------------
    wall_thickness_cells = max(1, wall_thickness)        # clamp to >= 1
    corridor_thickness_cells = 1                          # one-cell-wide corridors
    cell_pitch = wall_thickness_cells + corridor_thickness_cells

    # How many corridor cells fit along each axis (at least 2x2 of them).
    corridor_grid_columns = max(2, (width  - wall_thickness_cells) // cell_pitch)
    corridor_grid_rows    = max(2, (height - wall_thickness_cells) // cell_pitch)

    # Final pixel/character dimensions of the rendered map. We add a
    # trailing wall_thickness so the map is bordered by wall on all sides.
    total_grid_width  = corridor_grid_columns * cell_pitch + wall_thickness_cells
    total_grid_height = corridor_grid_rows    * cell_pitch + wall_thickness_cells

    # The map itself, initialised entirely as wall. Carving punches
    # corridor characters into this grid.
    dungeon_grid = [
        [wall_char] * total_grid_width
        for _ in range(total_grid_height)
    ]

    # Tracks which corridor cells have already been visited by the
    # carving algorithm.
    visited_corridor_cells = [
        [False] * corridor_grid_columns
        for _ in range(corridor_grid_rows)
    ]

    # ------------------------------------------------------------------
    # Helpers to translate between "corridor-cell coordinates" (cr, cc)
    # — used by the maze algorithms — and "grid-character coordinates"
    # (r, c) — used to write into `dungeon_grid`.
    # ------------------------------------------------------------------
    def corridor_cell_to_grid_position(corridor_row, corridor_column):
        """
        Translate a corridor-cell index (corridor_row, corridor_column)
        into the (grid_row, grid_column) of its single corridor character
        in `dungeon_grid`.
        """
        grid_row    = wall_thickness_cells + corridor_row    * cell_pitch
        grid_column = wall_thickness_cells + corridor_column * cell_pitch
        return grid_row, grid_column

    def carve_corridor_cell(corridor_row, corridor_column):
        """
        Punch a single corridor character into `dungeon_grid` at the
        position of corridor-cell (corridor_row, corridor_column).
        """
        grid_row, grid_column = corridor_cell_to_grid_position(
            corridor_row, corridor_column
        )
        dungeon_grid[grid_row][grid_column] = corridor_char

    def carve_corridor_between_cells(
        from_corridor_row, from_corridor_column,
        to_corridor_row,   to_corridor_column,
    ):
        """
        Punch a contiguous corridor — including the wall segment
        between them — connecting two adjacent corridor cells. The two
        cells must be axis-aligned neighbors in corridor-cell space.
        """
        from_grid_row, from_grid_column = corridor_cell_to_grid_position(
            from_corridor_row, from_corridor_column
        )
        to_grid_row, to_grid_column = corridor_cell_to_grid_position(
            to_corridor_row, to_corridor_column
        )

        if from_grid_row == to_grid_row:
            # Horizontal carve: same row, sweep all columns between them.
            for grid_column in range(
                min(from_grid_column, to_grid_column),
                max(from_grid_column, to_grid_column) + 1,
            ):
                dungeon_grid[from_grid_row][grid_column] = corridor_char
        else:
            # Vertical carve: same column, sweep all rows between them.
            for grid_row in range(
                min(from_grid_row, to_grid_row),
                max(from_grid_row, to_grid_row) + 1,
            ):
                dungeon_grid[grid_row][from_grid_column] = corridor_char

    # ------------------------------------------------------------------
    # MAZE CARVING
    # ------------------------------------------------------------------
    if algorithm == 'dfs':
        # Recursive-backtracker (iterative). Pick a random start cell,
        # repeatedly walk to a random unvisited neighbor; when stuck,
        # backtrack via the explicit stack.
        start_corridor_row    = random_number_generator.randrange(corridor_grid_rows)
        start_corridor_column = random_number_generator.randrange(corridor_grid_columns)
        visited_corridor_cells[start_corridor_row][start_corridor_column] = True
        carve_corridor_cell(start_corridor_row, start_corridor_column)

        depth_first_stack = [(start_corridor_row, start_corridor_column)]
        while depth_first_stack:
            current_corridor_row, current_corridor_column = depth_first_stack[-1]

            # Collect axis-aligned neighbors that have not yet been visited.
            unvisited_neighbors = [
                (current_corridor_row + delta_row,
                 current_corridor_column + delta_column)
                for delta_row, delta_column in ((-1, 0), (1, 0), (0, -1), (0, 1))
                if 0 <= current_corridor_row    + delta_row    < corridor_grid_rows
                and 0 <= current_corridor_column + delta_column < corridor_grid_columns
                and not visited_corridor_cells[
                    current_corridor_row    + delta_row
                ][   current_corridor_column + delta_column]
            ]

            if not unvisited_neighbors:
                # Dead end -> backtrack.
                depth_first_stack.pop()
                continue

            chosen_neighbor_row, chosen_neighbor_column = random_number_generator.choice(
                unvisited_neighbors
            )
            visited_corridor_cells[chosen_neighbor_row][chosen_neighbor_column] = True
            carve_corridor_between_cells(
                current_corridor_row, current_corridor_column,
                chosen_neighbor_row,  chosen_neighbor_column,
            )
            depth_first_stack.append((chosen_neighbor_row, chosen_neighbor_column))

    elif algorithm == 'prim':
        # Randomized Prim's: maintain a "frontier" of (unvisited cell,
        # visited cell that touches it) edges; repeatedly pick a random
        # frontier edge and carve through it.
        start_corridor_row    = random_number_generator.randrange(corridor_grid_rows)
        start_corridor_column = random_number_generator.randrange(corridor_grid_columns)
        visited_corridor_cells[start_corridor_row][start_corridor_column] = True
        carve_corridor_cell(start_corridor_row, start_corridor_column)

        frontier_edges = []  # each entry: (neighbor_row, neighbor_col, from_row, from_col)

        def push_frontier_neighbors_of(
            current_corridor_row, current_corridor_column
        ):
            """
            Add every unvisited 4-neighbor of (current_corridor_row,
            current_corridor_column) onto the frontier list, tagged
            with the cell they came FROM.
            """
            for delta_row, delta_column in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                neighbor_corridor_row    = current_corridor_row    + delta_row
                neighbor_corridor_column = current_corridor_column + delta_column
                if (
                    0 <= neighbor_corridor_row    < corridor_grid_rows
                    and 0 <= neighbor_corridor_column < corridor_grid_columns
                    and not visited_corridor_cells[
                        neighbor_corridor_row
                    ][   neighbor_corridor_column]
                ):
                    frontier_edges.append((
                        neighbor_corridor_row,
                        neighbor_corridor_column,
                        current_corridor_row,
                        current_corridor_column,
                    ))

        push_frontier_neighbors_of(start_corridor_row, start_corridor_column)

        while frontier_edges:
            # Pop a random edge from the frontier (random index, swap-free pop).
            frontier_index = random_number_generator.randrange(len(frontier_edges))
            (
                neighbor_corridor_row,
                neighbor_corridor_column,
                origin_corridor_row,
                origin_corridor_column,
            ) = frontier_edges.pop(frontier_index)

            # The neighbor may have been visited via some other edge
            # popped earlier; if so, skip.
            if visited_corridor_cells[neighbor_corridor_row][neighbor_corridor_column]:
                continue

            visited_corridor_cells[neighbor_corridor_row][neighbor_corridor_column] = True
            carve_corridor_between_cells(
                origin_corridor_row,   origin_corridor_column,
                neighbor_corridor_row, neighbor_corridor_column,
            )
            push_frontier_neighbors_of(neighbor_corridor_row, neighbor_corridor_column)

    else:
        raise ValueError(
            f"unknown algorithm: {algorithm!r} "
            f"(expected 'dfs' or 'prim')"
        )

    # ------------------------------------------------------------------
    # BRAIDING (loop introduction).
    #
    # The carve above produces a "perfect maze" — one path between any
    # two cells. For dungeons we typically want some loops so the player
    # can take alternate routes. For each pair of axis-adjacent corridor
    # cells whose between-wall is still solid, knock that wall out with
    # probability `loopiness`.
    # ------------------------------------------------------------------
    if loopiness > 0:
        all_corridor_cells = [
            (corridor_row, corridor_column)
            for corridor_row    in range(corridor_grid_rows)
            for corridor_column in range(corridor_grid_columns)
        ]
        random_number_generator.shuffle(all_corridor_cells)

        for current_corridor_row, current_corridor_column in all_corridor_cells:
            # Only check south and east neighbors to avoid double-checking pairs.
            for delta_row, delta_column in ((1, 0), (0, 1)):
                neighbor_corridor_row    = current_corridor_row    + delta_row
                neighbor_corridor_column = current_corridor_column + delta_column
                if not (
                    0 <= neighbor_corridor_row    < corridor_grid_rows
                    and 0 <= neighbor_corridor_column < corridor_grid_columns
                ):
                    continue

                from_grid_row, from_grid_column = corridor_cell_to_grid_position(
                    current_corridor_row, current_corridor_column
                )
                to_grid_row, to_grid_column = corridor_cell_to_grid_position(
                    neighbor_corridor_row, neighbor_corridor_column
                )

                # Inspect the midpoint character: if it is still wall,
                # this pair is currently NOT directly connected.
                midpoint_grid_row    = (from_grid_row    + to_grid_row)    // 2
                midpoint_grid_column = (from_grid_column + to_grid_column) // 2

                if (
                    dungeon_grid[midpoint_grid_row][midpoint_grid_column] == wall_char
                    and random_number_generator.random() < loopiness
                ):
                    carve_corridor_between_cells(
                        current_corridor_row,  current_corridor_column,
                        neighbor_corridor_row, neighbor_corridor_column,
                    )

    # ------------------------------------------------------------------
    # START / END placement (approximate graph diameter via double BFS).
    #
    # 1. Pick any corridor cell as a seed.
    # 2. BFS from the seed; record the farthest corridor cell reachable.
    # 3. BFS again from that farthest cell; the new farthest cell is one
    #    end of an approximate longest shortest path.
    # The two endpoints become start ('P') and end ('S').
    # ------------------------------------------------------------------
    def breadth_first_find_farthest_corridor_cell(source_grid_position):
        """
        Run a 4-connected BFS over corridor characters in `dungeon_grid`,
        starting at `source_grid_position` (a (grid_row, grid_column)
        tuple), and return the (grid_row, grid_column) of the corridor
        cell with the greatest BFS distance from the source.
        """
        distance_from_source = {source_grid_position: 0}
        breadth_first_queue = deque([source_grid_position])
        farthest_cell_so_far = source_grid_position

        while breadth_first_queue:
            current_grid_row, current_grid_column = breadth_first_queue.popleft()

            if (
                distance_from_source[(current_grid_row, current_grid_column)]
                > distance_from_source[farthest_cell_so_far]
            ):
                farthest_cell_so_far = (current_grid_row, current_grid_column)

            for delta_row, delta_column in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                neighbor_grid_row    = current_grid_row    + delta_row
                neighbor_grid_column = current_grid_column + delta_column
                if (
                    0 <= neighbor_grid_row    < total_grid_height
                    and 0 <= neighbor_grid_column < total_grid_width
                    and dungeon_grid[neighbor_grid_row][neighbor_grid_column] == corridor_char
                    and (neighbor_grid_row, neighbor_grid_column) not in distance_from_source
                ):
                    distance_from_source[(neighbor_grid_row, neighbor_grid_column)] = (
                        distance_from_source[(current_grid_row, current_grid_column)] + 1
                    )
                    breadth_first_queue.append((neighbor_grid_row, neighbor_grid_column))

        return farthest_cell_so_far

    # Find any corridor character to seed the diameter search.
    breadth_first_search_source = next(
        (grid_row, grid_column)
        for grid_row    in range(total_grid_height)
        for grid_column in range(total_grid_width)
        if dungeon_grid[grid_row][grid_column] == corridor_char
    )
    farthest_from_arbitrary_seed   = breadth_first_find_farthest_corridor_cell(
        breadth_first_search_source
    )
    diameter_opposite_endpoint     = breadth_first_find_farthest_corridor_cell(
        farthest_from_arbitrary_seed
    )

    # ------------------------------------------------------------------
    # DOOR placement.
    #
    # A wall cell is "eligible" to become a door if and only if:
    #   - it currently shows wall_char, AND
    #   - exactly ONE of its 4 neighbors is corridor_char (i.e. a single
    #     corridor approaches it), AND
    #   - the cell directly OPPOSITE that corridor neighbor is also
    #     wall_char (so a future room could plausibly lie on the far
    #     side of the door).
    #
    # We then shuffle, greedily place up to `door_density * eligible`
    # doors while honoring `min_door_spacing` (Manhattan).
    # ------------------------------------------------------------------
    eligible_door_positions = []
    for grid_row in range(1, total_grid_height - 1):
        for grid_column in range(1, total_grid_width - 1):
            if dungeon_grid[grid_row][grid_column] != wall_char:
                continue

            corridor_neighbor_directions = [
                (delta_row, delta_column)
                for delta_row, delta_column in ((-1, 0), (1, 0), (0, -1), (0, 1))
                if dungeon_grid[grid_row + delta_row][grid_column + delta_column] == corridor_char
            ]
            if len(corridor_neighbor_directions) != 1:
                continue

            corridor_delta_row, corridor_delta_column = corridor_neighbor_directions[0]
            opposite_grid_row    = grid_row    - corridor_delta_row
            opposite_grid_column = grid_column - corridor_delta_column
            if dungeon_grid[opposite_grid_row][opposite_grid_column] != wall_char:
                continue

            eligible_door_positions.append((grid_row, grid_column))

    random_number_generator.shuffle(eligible_door_positions)

    placed_door_positions = []
    target_door_count = int(len(eligible_door_positions) * door_density)

    for candidate_grid_row, candidate_grid_column in eligible_door_positions:
        if len(placed_door_positions) >= target_door_count:
            break

        # Reject candidates that are too close to any already-placed door.
        too_close_to_existing_door = any(
            abs(placed_grid_row - candidate_grid_row)
            + abs(placed_grid_column - candidate_grid_column)
            < min_door_spacing
            for placed_grid_row, placed_grid_column in placed_door_positions
        )
        if too_close_to_existing_door:
            continue

        dungeon_grid[candidate_grid_row][candidate_grid_column] = door_char
        placed_door_positions.append((candidate_grid_row, candidate_grid_column))

    # ------------------------------------------------------------------
    # SPECIAL door upgrades.
    # Re-tag a random subset of the placed doors as `special_char`
    # (e.g. trapped, locked, secret, vault, GM/DM-defined).
    # ------------------------------------------------------------------
    random_number_generator.shuffle(placed_door_positions)
    for special_grid_row, special_grid_column in placed_door_positions[:special_room_count]:
        dungeon_grid[special_grid_row][special_grid_column] = special_char

    # ------------------------------------------------------------------
    # Stamp the start ('P') and end ('S') tiles at the diameter endpoints.
    # ------------------------------------------------------------------
    dungeon_grid[farthest_from_arbitrary_seed[0]][farthest_from_arbitrary_seed[1]] = start_char
    dungeon_grid[diameter_opposite_endpoint[0]][diameter_opposite_endpoint[1]] = end_char

    # ------------------------------------------------------------------
    # Final return: list of strings, one per row.
    # ------------------------------------------------------------------
    return [''.join(row_characters) for row_characters in dungeon_grid]


# Example of consuming the output:
#     generated_map_rows_list = dungeon_halls_map(random_seed=42)
#     generated_map_string    = '\n'.join(generated_map_rows_list)
#     print(generated_map_string)


# if __name__ == '__main__':
#     import sys
#     command_line_random_seed = int(sys.argv[1]) if len(sys.argv) > 1 else 7
#     for one_map_row_string in dungeon_halls_map(random_seed=command_line_random_seed):
#         print(one_map_row_string)
#     print(f"\n[random_seed={command_line_random_seed}]")

"""
fog_walk_dungeon.py  (v2)

Interactive fog-of-war walker for ASCII dungeon maps produced by
`dungeon_halls_map(...)` (see your generator module).

What changed from v1
--------------------
1. No more "(press Enter to continue)" prompts on blocked / unknown moves.
   Instead, a `status_message_text` is printed under the map on the next
   redraw. The game never pauses except at the single Move> prompt.
2. Multi-level descent: when `go_down_stairs=True` and a
   `next_level_generator_function` is supplied, stepping onto the
   `end_char` ('S') generates a fresh dungeon and continues seamlessly.
3. New visibility sub-rule: "see one-space into a hall, and the wall
   facing them" — implemented as a 1-cell perpendicular peek beside
   every visible cardinal-ray cell (and beside the player), plus a
   second perpendicular cell IF the first peek lands on an open
   hallway (so you see the wall capping that one-cell glance).
4. Returns a structured summary dict with per-level and total stats.

Visibility model (in detail)
----------------------------
From the party's current cell:

  - Cast four cardinal rays (N, S, E, W). Each ray reveals up to
    `steps_seen_ahead` cells. The first wall along the ray is
    revealed (you can SEE the wall) and stops that ray.
  - At every revealed non-wall cell along each ray (and at the
    party's own cell), reveal the two perpendicular flanking cells
    (1 step left and 1 step right of the ray). This is what shows
    you the corridor walls AND a 1-cell peek into any side opening.
  - If a perpendicular peek cell is itself open hallway, also reveal
    one more cell in that perpendicular direction. This is "the wall
    facing them" — exactly one extra cell, so you do NOT see deeper
    around the corner.

This satisfies all of:
  * "straight up to N spaces, including walls along straight ahead"
  * "one-space into a hall, and the wall facing them"
  * "cannot see around corners" (max two perpendicular cells, only
    when the first is an opening; never extends along the side hall)

Walkability
-----------
By default the party may step onto:
    {hallway_char, end_char, *door_chars}
plus the player's own marker (so the start cell is valid). Override
this with the `walkable_chars` parameter. Walls are never walkable
unless explicitly added.
"""

import os
import sys
import traceback


def fog_walk_dungeon(
    ascii_map,
    fog_char='~',
    steps_seen_ahead=3,
    forget_breadcrumbs=False,
    hallway_char='.',
    wall_char='#',
    player_char='P',
    end_char='S',
    door_chars=('O', 'X'),
    walkable_chars=None,
    go_down_stairs=True,
    next_level_generator_function=None,
    max_levels=None,
    go_north='w',
    go_south='s',
    go_east='d',
    go_west='a',
    quit_command='q',
    clear_terminal=True,
):
    """
    Run an interactive fog-of-war walk over an ASCII dungeon map,
    optionally descending to fresh dungeon levels when the party
    reaches the stairs cell.

    Parameters
    ----------
    ascii_map : str | list[str]
        The starting dungeon map. Either a single string with rows
        separated by '\\n', or a list of strings (one per row). Rows
        of unequal length are right-padded with spaces to the longest
        row.
    fog_char : str, optional
        Single character drawn for any cell that is not currently
        visible (and, if `forget_breadcrumbs` is True, also for any
        cell not currently visible regardless of history).
        Default '~'.
    steps_seen_ahead : int, optional
        Maximum number of cells the party can see in each cardinal
        direction. The first wall along a ray is revealed and stops
        the ray. Must be >= 0. Default 3.
    forget_breadcrumbs : bool, optional
        If True, only currently-visible cells are drawn; previously
        seen cells revert to fog. If False (default), any cell ever
        seen on the current level remains revealed for that level.
        Note: revealed memory does NOT carry across descents.
    hallway_char : str, optional
        Character representing walkable corridor floor. Default '.'.
    wall_char : str, optional
        Character representing an opaque, impassable wall. Walls
        block both movement and line of sight. Default '#'.
    player_char : str, optional
        Character marking the party. The map MUST contain at least
        one such cell on every level (the first found is used).
        Default 'P'.
    end_char : str, optional
        Character marking the goal cell (stairs down). Default 'S'.
    door_chars : tuple[str, ...], optional
        Door / special-door characters. Used only when building the
        default `walkable_chars` set. Default ('O', 'X').
    walkable_chars : Iterable[str] | None, optional
        Characters the party is allowed to step onto. If None
        (default), built from {hallway_char, end_char, *door_chars}.
        The player_char is always walkable so the start cell works.
    go_down_stairs : bool, optional
        If True (default), reaching `end_char` triggers a level
        descent IF `next_level_generator_function` is supplied.
        If False, reaching `end_char` ends the walk with outcome
        'reached_end'.
    next_level_generator_function : callable | None, optional
        A zero-argument callable returning the next level as a
        str (rows joined by '\\n') or a list[str]. Required for
        multi-level descent. If None and `go_down_stairs` is True,
        the first descent simply ends the game with 'reached_end'.
    max_levels : int | None, optional
        If set, after completing this many levels (i.e. stepping on
        stairs `max_levels` times) the game ends successfully with
        outcome 'reached_max_levels'. None (default) means unlimited.
    go_north, go_south, go_east, go_west : str, optional
        Single-character movement commands. Defaults: w / s / d / a.
    quit_command : str, optional
        Single-character command to exit cleanly. Default 'q'.
    clear_terminal : bool, optional
        If True (default), attempt to clear the screen between
        frames using IPython.display.clear_output (notebook) or the
        platform 'clear'/'cls' (CLI). Best-effort; never fatal.

    Returns
    -------
    dict
        Summary with keys:
          'outcome'                : 'reached_end' | 'reached_max_levels'
                                   | 'quit' | 'input_closed' | 'error'
          'total_move_count'       : int, moves across all levels
          'levels_cleared'         : int, stairs reached count
          'final_level_index'      : int, 1-based current level
          'final_row'              : int
          'final_col'              : int
          'final_revealed_count'   : int
          'error_traceback'        : str | None

    Raises
    ------
    TypeError
        If `ascii_map` is neither str nor list[str], or
        `next_level_generator_function` is provided but not callable.
    ValueError
        If the parsed map is empty / zero-width, `player_char` is
        missing on a generated level, or `steps_seen_ahead` < 0.
    """

    # ----------------------------------------------------------------
    # Parameter validation with explicit, helpful error messages.
    # ----------------------------------------------------------------
    if not isinstance(steps_seen_ahead, int):
        raise TypeError(
            f"steps_seen_ahead must be int, got "
            f"{type(steps_seen_ahead).__name__}"
        )
    if steps_seen_ahead < 0:
        raise ValueError(
            f"steps_seen_ahead must be >= 0, got {steps_seen_ahead}"
        )
    for parameter_name, parameter_value in (
        ('fog_char', fog_char),
        ('hallway_char', hallway_char),
        ('wall_char', wall_char),
        ('player_char', player_char),
        ('end_char', end_char),
        ('go_north', go_north),
        ('go_south', go_south),
        ('go_east', go_east),
        ('go_west', go_west),
        ('quit_command', quit_command),
    ):
        if not isinstance(parameter_value, str) or len(parameter_value) != 1:
            raise ValueError(
                f"{parameter_name} must be a single-character string, "
                f"got {parameter_value!r}"
            )
    if (next_level_generator_function is not None
            and not callable(next_level_generator_function)):
        raise TypeError(
            "next_level_generator_function must be callable or None, "
            f"got {type(next_level_generator_function).__name__}"
        )
    if max_levels is not None:
        if not isinstance(max_levels, int) or max_levels < 1:
            raise ValueError(
                f"max_levels must be a positive int or None, got {max_levels!r}"
            )

    # ----------------------------------------------------------------
    # Build the walkable-character set.
    # ----------------------------------------------------------------
    if walkable_chars is None:
        walkable_chars_set = {hallway_char, end_char}
        for door_character in door_chars:
            walkable_chars_set.add(door_character)
    else:
        walkable_chars_set = set(walkable_chars)
    # The player's own marker is always walkable (start cell).
    walkable_chars_set.add(player_char)

    # ----------------------------------------------------------------
    # Helper: parse a map (str or list[str]) into a mutable 2-D grid.
    # Returns (grid_list_of_lists, height, width).
    # ----------------------------------------------------------------
    def parse_ascii_map_into_grid(map_input):
        """
        Convert `map_input` (str or list[str]) into a uniformly-padded
        2-D list of single-character cells, plus its height and width.
        Trailing fully-empty rows are stripped. Ragged rows are
        space-padded to the longest row width.
        """
        if isinstance(map_input, str):
            split_rows_list = map_input.split('\n')
        elif isinstance(map_input, list):
            for entry_index, entry_value in enumerate(map_input):
                if not isinstance(entry_value, str):
                    raise TypeError(
                        f"map row [{entry_index}] is "
                        f"{type(entry_value).__name__}, expected str"
                    )
            split_rows_list = list(map_input)
        else:
            raise TypeError(
                f"ascii_map must be str or list[str], got "
                f"{type(map_input).__name__}"
            )

        # Strip trailing fully-empty rows.
        while split_rows_list and split_rows_list[-1] == '':
            split_rows_list.pop()

        if len(split_rows_list) == 0:
            raise ValueError("ascii_map is empty after parsing.")

        grid_height_local = len(split_rows_list)
        grid_width_local = max(len(row_text) for row_text in split_rows_list)
        if grid_width_local == 0:
            raise ValueError("ascii_map has zero-width rows.")

        padded_grid_local = [
            list(row_text.ljust(grid_width_local))
            for row_text in split_rows_list
        ]
        return padded_grid_local, grid_height_local, grid_width_local

    # ----------------------------------------------------------------
    # Helper: locate the player's starting cell on a fresh grid.
    # Replaces the player marker with hallway_char so the player is a
    # pure visual overlay during render.
    # ----------------------------------------------------------------
    def locate_and_normalize_player(dungeon_grid_param,
                                    grid_height_param,
                                    grid_width_param):
        """
        Find the first cell equal to `player_char` in `dungeon_grid_param`,
        replace it with `hallway_char` (so renders can overlay 'P'),
        and return (player_row, player_col).
        """
        for scan_row_index in range(grid_height_param):
            for scan_col_index in range(grid_width_param):
                if dungeon_grid_param[scan_row_index][scan_col_index] == player_char:
                    dungeon_grid_param[scan_row_index][scan_col_index] = hallway_char
                    return scan_row_index, scan_col_index
        raise ValueError(
            f"Player character {player_char!r} not found anywhere in the map."
        )

    # ----------------------------------------------------------------
    # Helper: best-effort screen clear (notebook + CLI). Non-fatal.
    # We use clear_output(wait=False) to avoid the wait=True race that
    # can interact poorly with input() in some Jupyter front-ends.
    # ----------------------------------------------------------------
    def clear_screen_safely():
        """Best-effort visual clear; failure is swallowed by design."""
        if not clear_terminal:
            return
        try:
            from IPython.display import clear_output as ipython_clear_output
            ipython_clear_output(wait=False)
            return
        except Exception:
            pass
        try:
            os.system('cls' if os.name == 'nt' else 'clear')
            return
        except Exception:
            sys.stdout.write('\n' * 2)
            sys.stdout.flush()

    # ----------------------------------------------------------------
    # State that spans levels.
    # ----------------------------------------------------------------
    current_ascii_map = ascii_map
    total_move_count = 0
    levels_cleared_count = 0
    current_level_index = 1
    error_traceback_text = None
    outcome_label = 'quit'

    # State that gets re-initialized per level (declared here so that
    # the final return summary can reference them after errors).
    dungeon_grid = []
    grid_height = 0
    grid_width = 0
    player_row_index = 0
    player_col_index = 0
    revealed_cells_set = set()

    try:
        # ------------------------------------------------------------
        # Outer loop: one iteration per dungeon level.
        # ------------------------------------------------------------
        while True:
            # Parse / set up this level.
            dungeon_grid, grid_height, grid_width = parse_ascii_map_into_grid(
                current_ascii_map
            )
            player_row_index, player_col_index = locate_and_normalize_player(
                dungeon_grid, grid_height, grid_width
            )
            revealed_cells_set = set()
            level_move_count = 0
            status_message_text = (
                f"Welcome to level {current_level_index}. "
                f"Find the stairs ({end_char})."
            )

            # --------------------------------------------------------
            # Helper: compute currently-visible cell set from the
            # party's current position. Closes over dungeon_grid /
            # grid_height / grid_width / steps_seen_ahead.
            # --------------------------------------------------------
            def compute_currently_visible_cells(party_row, party_col):
                """
                Return the set of (row, col) cells currently within line
                of sight, per the visibility model in this module's
                docstring.
                """
                visible_cells_local_set = {(party_row, party_col)}

                # Helper to test grid bounds.
                def in_bounds(row_check, col_check):
                    return (0 <= row_check < grid_height
                            and 0 <= col_check < grid_width)

                # Always reveal the four cells immediately adjacent to
                # the party (so nearby walls and 1-cell peeks into side
                # openings always show, even if steps_seen_ahead is 0).
                for adj_dr, adj_dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    adj_r = party_row + adj_dr
                    adj_c = party_col + adj_dc
                    if in_bounds(adj_r, adj_c):
                        visible_cells_local_set.add((adj_r, adj_c))
                        # If that neighbor is open hallway, peek one more
                        # cell perpendicular to nothing (same direction)
                        # — i.e. the "wall facing them" if they glance in.
                        if (dungeon_grid[adj_r][adj_c] != wall_char):
                            adj2_r = adj_r + adj_dr
                            adj2_c = adj_c + adj_dc
                            if in_bounds(adj2_r, adj2_c):
                                # Only add it if the immediate neighbor
                                # was an opening (otherwise we'd be
                                # seeing past a wall).
                                if dungeon_grid[adj_r][adj_c] != wall_char:
                                    # Note: the cardinal-ray pass below
                                    # will also handle this; we keep it
                                    # here so the rule still holds when
                                    # steps_seen_ahead == 0.
                                    visible_cells_local_set.add(
                                        (adj2_r, adj2_c)
                                    )

                # Cardinal rays: up to steps_seen_ahead cells in each
                # of the four directions, stopping at (and including)
                # the first wall.
                cardinal_directions = ((-1, 0), (1, 0), (0, -1), (0, 1))
                for ray_dr, ray_dc in cardinal_directions:
                    for step_offset in range(1, steps_seen_ahead + 1):
                        ray_r = party_row + ray_dr * step_offset
                        ray_c = party_col + ray_dc * step_offset
                        if not in_bounds(ray_r, ray_c):
                            break
                        visible_cells_local_set.add((ray_r, ray_c))
                        ray_cell_char = dungeon_grid[ray_r][ray_c]
                        if ray_cell_char == wall_char:
                            # Wall is visible but blocks further sight.
                            break

                        # Reveal the two perpendicular flanking cells of
                        # this visible non-wall ray cell. These are the
                        # corridor walls / 1-cell side-passage peeks.
                        # 90-degree rotations of (ray_dr, ray_dc):
                        perpendicular_pair = (
                            (ray_dc, ray_dr),
                            (-ray_dc, -ray_dr),
                        )
                        for perp_dr, perp_dc in perpendicular_pair:
                            peek1_r = ray_r + perp_dr
                            peek1_c = ray_c + perp_dc
                            if not in_bounds(peek1_r, peek1_c):
                                continue
                            visible_cells_local_set.add((peek1_r, peek1_c))
                            # If the 1-step peek is open hallway / door,
                            # reveal exactly ONE more cell perpendicular
                            # — "the wall facing them". This must NEVER
                            # extend further: that would be seeing
                            # around the corner.
                            peek1_char = dungeon_grid[peek1_r][peek1_c]
                            if peek1_char != wall_char:
                                peek2_r = peek1_r + perp_dr
                                peek2_c = peek1_c + perp_dc
                                if in_bounds(peek2_r, peek2_c):
                                    visible_cells_local_set.add(
                                        (peek2_r, peek2_c)
                                    )

                return visible_cells_local_set

            # --------------------------------------------------------
            # Helper: render the current frame to a single string.
            # --------------------------------------------------------
            def render_current_view(party_row, party_col):
                """
                Build the string-rendering of the dungeon under the
                current fog rules, with the player overlaid at
                (party_row, party_col).
                """
                currently_visible_set = compute_currently_visible_cells(
                    party_row, party_col
                )
                if not forget_breadcrumbs:
                    revealed_cells_set.update(currently_visible_set)
                    cells_to_draw_set = revealed_cells_set
                else:
                    cells_to_draw_set = currently_visible_set

                rendered_row_strings_list = []
                for render_row_index in range(grid_height):
                    row_character_list = []
                    for render_col_index in range(grid_width):
                        if (render_row_index == party_row
                                and render_col_index == party_col):
                            row_character_list.append(player_char)
                        elif (render_row_index, render_col_index) in cells_to_draw_set:
                            row_character_list.append(
                                dungeon_grid[render_row_index][render_col_index]
                            )
                        else:
                            row_character_list.append(fog_char)
                    rendered_row_strings_list.append(
                        ''.join(row_character_list)
                    )
                return '\n'.join(rendered_row_strings_list)

            # --------------------------------------------------------
            # Inner loop: one iteration per move attempt on this level.
            # --------------------------------------------------------
            level_descended = False
            while True:
                clear_screen_safely()
                print(render_current_view(player_row_index, player_col_index))
                print(
                    f"Level {current_level_index}   "
                    f"Moves this level: {level_move_count}   "
                    f"Total moves: {total_move_count}"
                )
                print(
                    f"Move: {go_north}=N  {go_south}=S  "
                    f"{go_east}=E  {go_west}=W   "
                    f"Quit: {quit_command}"
                )
                if status_message_text:
                    print(f"> {status_message_text}")

                # Single input per frame. No other input() calls.
                try:
                    user_input_text = input("Move> ")
                except EOFError:
                    print("\n[input stream closed]")
                    outcome_label = 'input_closed'
                    return _build_summary(
                        outcome_label, total_move_count,
                        levels_cleared_count, current_level_index,
                        player_row_index, player_col_index,
                        revealed_cells_set, error_traceback_text,
                    )

                user_input_text = user_input_text.strip().lower()
                if user_input_text == '':
                    status_message_text = "(empty input — type a move key)"
                    continue

                command_character = user_input_text[0]

                if command_character == quit_command:
                    print("Quitting fog walk.")
                    outcome_label = 'quit'
                    return _build_summary(
                        outcome_label, total_move_count,
                        levels_cleared_count, current_level_index,
                        player_row_index, player_col_index,
                        revealed_cells_set, error_traceback_text,
                    )

                # Translate command to movement delta.
                move_delta_row = 0
                move_delta_col = 0
                if command_character == go_north:
                    move_delta_row = -1
                elif command_character == go_south:
                    move_delta_row = 1
                elif command_character == go_west:
                    move_delta_col = -1
                elif command_character == go_east:
                    move_delta_col = 1
                else:
                    status_message_text = (
                        f"Unknown command {command_character!r}. "
                        f"Use {go_north}/{go_south}/{go_east}/{go_west} "
                        f"or {quit_command}."
                    )
                    continue

                candidate_row = player_row_index + move_delta_row
                candidate_col = player_col_index + move_delta_col

                # Bounds check.
                if not (0 <= candidate_row < grid_height
                        and 0 <= candidate_col < grid_width):
                    status_message_text = "Blocked: edge of map."
                    continue

                # Walkability check.
                target_cell_character = dungeon_grid[candidate_row][candidate_col]
                if target_cell_character not in walkable_chars_set:
                    status_message_text = (
                        f"Blocked: cannot enter {target_cell_character!r}."
                    )
                    continue

                # Commit the move.
                player_row_index = candidate_row
                player_col_index = candidate_col
                level_move_count += 1
                total_move_count += 1
                status_message_text = ""

                # Stairs handling.
                if target_cell_character == end_char:
                    levels_cleared_count += 1

                    # Final reveal/render of this level before descent.
                    clear_screen_safely()
                    print(render_current_view(
                        player_row_index, player_col_index
                    ))
                    print(
                        f"Reached stairs on level {current_level_index} "
                        f"in {level_move_count} moves."
                    )

                    # Stop conditions for descent.
                    reached_max_levels = (
                        max_levels is not None
                        and levels_cleared_count >= max_levels
                    )
                    if reached_max_levels:
                        outcome_label = 'reached_max_levels'
                        return _build_summary(
                            outcome_label, total_move_count,
                            levels_cleared_count, current_level_index,
                            player_row_index, player_col_index,
                            revealed_cells_set, error_traceback_text,
                        )

                    if not go_down_stairs or next_level_generator_function is None:
                        outcome_label = 'reached_end'
                        return _build_summary(
                            outcome_label, total_move_count,
                            levels_cleared_count, current_level_index,
                            player_row_index, player_col_index,
                            revealed_cells_set, error_traceback_text,
                        )

                    # Generate the next level. Catch and report any
                    # generator failure with a clear message.
                    try:
                        generated_next_map = next_level_generator_function()
                    except Exception:
                        error_traceback_text = traceback.format_exc()
                        print(
                            "next_level_generator_function raised an "
                            "exception while generating the next level:"
                        )
                        print(error_traceback_text)
                        outcome_label = 'error'
                        return _build_summary(
                            outcome_label, total_move_count,
                            levels_cleared_count, current_level_index,
                            player_row_index, player_col_index,
                            revealed_cells_set, error_traceback_text,
                        )

                    # Brief inline prompt so the player can see "you
                    # reached the stairs" before descending. This is
                    # the ONE intentional pause besides Move>.
                    try:
                        input("(press Enter to descend to the next level) ")
                    except EOFError:
                        outcome_label = 'input_closed'
                        return _build_summary(
                            outcome_label, total_move_count,
                            levels_cleared_count, current_level_index,
                            player_row_index, player_col_index,
                            revealed_cells_set, error_traceback_text,
                        )

                    current_ascii_map = generated_next_map
                    current_level_index += 1
                    level_descended = True
                    break  # break inner loop -> outer loop re-inits

                # Otherwise just keep walking on this level.
                # (Loop continues.)

            # If we got here without descending, something logical
            # broke. As a safety, exit cleanly.
            if not level_descended:
                outcome_label = 'quit'
                return _build_summary(
                    outcome_label, total_move_count,
                    levels_cleared_count, current_level_index,
                    player_row_index, player_col_index,
                    revealed_cells_set, error_traceback_text,
                )

    except KeyboardInterrupt:
        print("\n[interrupted by user]")
        outcome_label = 'quit'
    except Exception:
        # Capture and report any unexpected exception. We never silently
        # swallow errors — they go to stdout and into the summary.
        error_traceback_text = traceback.format_exc()
        outcome_label = 'error'
        print("An unexpected error occurred during fog_walk_dungeon:")
        print(error_traceback_text)

    return _build_summary(
        outcome_label, total_move_count,
        levels_cleared_count, current_level_index,
        player_row_index, player_col_index,
        revealed_cells_set, error_traceback_text,
    )


# --------------------------------------------------------------------
# Module-level helper: build the canonical summary dict. Kept outside
# the main function so all return paths share one definition.
# --------------------------------------------------------------------
def _build_summary(
    outcome_label_param,
    total_move_count_param,
    levels_cleared_count_param,
    current_level_index_param,
    final_row_param,
    final_col_param,
    revealed_cells_set_param,
    error_traceback_text_param,
):
    """
    Construct the summary dict returned by `fog_walk_dungeon` from
    its current state. See `fog_walk_dungeon` docstring for keys.
    """
    return {
        'outcome': outcome_label_param,
        'total_move_count': total_move_count_param,
        'levels_cleared': levels_cleared_count_param,
        'final_level_index': current_level_index_param,
        'final_row': final_row_param,
        'final_col': final_col_param,
        'final_revealed_count': len(revealed_cells_set_param),
        'error_traceback': error_traceback_text_param,
    }

# Cell 1: your dungeon_halls_map(...) is already defined above.

# Cell 2: define a zero-arg generator function with whatever
#         dungeon parameters you want; fog_walk_dungeon will call
#         it each time the party descends stairs.
def make_next_dungeon_level():
    """Return a fresh dungeon map as a list[str] for the next level."""
    return dungeon_halls_map(
        width=20,
        height=20,
        random_seed=None,        # None => fresh randomness each level
        wall_thickness=2,
        loopiness=0.12,
        door_density=0.30,
        min_door_spacing=4,
        special_room_count=3,
        algorithm='prim',
    )

# Cell 3: build the first level and start walking.
first_level_map_rows_list = make_next_dungeon_level()
first_level_map_string = '\n'.join(first_level_map_rows_list)

walk_summary_dict = fog_walk_dungeon(
    ascii_map=first_level_map_string,
    fog_char='~',
    steps_seen_ahead=4,
    forget_breadcrumbs=False,
    hallway_char='.',
    wall_char='#',
    player_char='P',
    end_char='S',
    door_chars=('O', 'X'),
    go_down_stairs=True,
    next_level_generator_function=make_next_dungeon_level,
    max_levels=5,                # cap; or None for endless
    go_north='w', go_south='s', go_east='d', go_west='a',
    quit_command='q',
    clear_terminal=True,
)

print(walk_summary_dict)
