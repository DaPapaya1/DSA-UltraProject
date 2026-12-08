"""
TODO:
Done: straight, bent (L-shape only), general, branching tree.
Not Done: 
"""
import random

from src.api import GenerationFailure, Terrain, TerrainGenerationSpec, TerrainTopology

# Up, down, left, right.
DIRECTIONS = [(-1, 0), (1, 0), (0, -1), (0, 1)]


class TerrainGenerator:
    """Keep state local; identical inputs must also agree across fresh instances."""

    def __init__(self) -> None:
        pass

    def generate_terrain(self, specification: TerrainGenerationSpec, seed: int) -> Terrain:
        spec = specification
        rng = random.Random(seed)

        if spec.topology == TerrainTopology.STRAIGHT_PATH:
            grid = self._make_straight(spec, rng)
        elif spec.topology == TerrainTopology.BENT_PATH:
            grid = self._make_bent(spec)
        elif spec.topology == TerrainTopology.BRANCHING_TREE:
            grid = self._make_tree(spec, rng)
        else:
            grid = self._make_general(spec, rng)  

        # FIX: also reject a grid whose floor count is outside the allowed range.
        if grid is None or not self._is_valid(spec, grid):
            raise GenerationFailure("TerrainGenerator", "no terrain fits the specification")

        # Convert the True/False grid into text rows.
        rows = []
        for r in range(spec.rows):
            text = ""
            for c in range(spec.columns):
                if grid[r][c]:
                    text = text + "."
                else:
                    text = text + "#"
            rows.append(text)
        return Terrain(tuple(rows))

    # FIX: new method, the final validity check.
    def _is_valid(self, spec, grid):
        floor = self._count_floor(grid)
        return spec.min_open_tiles <= floor <= spec.max_open_tiles

    def _empty_grid(self, spec):
        grid = []
        for r in range(spec.rows):
            grid.append([False] * spec.columns)
        return grid

    def _neighbors_in_grid(self, spec, r, c):
        """All cells next to (r, c) that are inside the board."""
        result = []
        for dr, dc in DIRECTIONS:
            nr = r + dr
            nc = c + dc
            if 0 <= nr < spec.rows and 0 <= nc < spec.columns:
                result.append((nr, nc))
        return result

    def _count_floor_neighbors(self, grid, spec, r, c):
        count = 0
        for nr, nc in self._neighbors_in_grid(spec, r, c):
            if grid[nr][nc]:
                count = count + 1
        return count

    def _count_floor(self, grid):
        count = 0
        for row in grid:
            for cell in row:
                if cell:
                    count = count + 1
        return count

    def _make_straight(self, spec, rng):
        """A single line of floor tiles along one row or one column."""
        if spec.columns > spec.rows or (spec.columns == spec.rows and rng.randrange(2) == 0):
            horizontal = True
            length = spec.columns
        else:
            horizontal = False
            length = spec.rows
        n = min(spec.max_open_tiles, length)
        if n < 2 or n < spec.min_open_tiles:
            return None

        grid = self._empty_grid(spec)
        offset = rng.randrange(length - n + 1)
        if horizontal:
            row = rng.randrange(spec.rows)
            for i in range(n):
                grid[row][offset + i] = True
        else:
            column = rng.randrange(spec.columns)
            for i in range(n):
                grid[offset + i][column] = True
        return grid

    def _make_bent(self, spec):
        """An L-shaped path: along the top row, then down one column.

        ....
        ...#      (example: 4 tiles across, then 2 down)
        """
        if spec.rows < 2 or spec.columns < 2:
            return None
        n = min(spec.max_open_tiles, spec.rows * spec.columns)
        while n >= max(spec.min_open_tiles, 3):
            vertical = min(spec.rows - 1, n - 2)
            horizontal = n - vertical
            if vertical >= 1 and 2 <= horizontal <= spec.columns:
                grid = self._empty_grid(spec)
                for c in range(horizontal):
                    grid[0][c] = True
                for r in range(1, vertical + 1):
                    grid[r][horizontal - 1] = True
                return grid
            n = n - 1
        return None

#BRANCHING TREES
    def _has_branch(self, spec, grid):
        """True if some floor cell touches three or more floor cells."""
        for r in range(spec.rows):
            for c in range(spec.columns):
                if grid[r][c] and self._count_floor_neighbors(grid, spec, r, c) >= 3:
                    return True
        return False

    def _pick_size(self, spec, rng, smallest):
        """A random floor-cell count inside the allowed range, or None."""
        low = max(spec.min_open_tiles, smallest)
        if low > spec.max_open_tiles:
            return None
        return rng.randint(low, spec.max_open_tiles)

    def _growth_cells(self, grid, spec):
        """Wall cells touching exactly one floor cell: (row, column, parent_row, parent_column)."""
        result = []
        for r in range(spec.rows):
            for c in range(spec.columns):
                if grid[r][c]:
                    continue
                parents = []
                for nr, nc in self._neighbors_in_grid(spec, r, c):
                    if grid[nr][nc]:
                        parents.append((nr, nc))
                if len(parents) == 1:
                    result.append((r, c, parents[0][0], parents[0][1]))
        return result

    def _make_tree(self, spec, rng):
        """Try up to max_attempts times to grow a tree that has a branch."""
        for _ in range(spec.max_attempts):
            grid = self._grow_tree(spec, rng)
            if grid is not None and self._has_branch(spec, grid):
                return grid
        return None

    def _grow_tree(self, spec, rng):
        """One attempt: grow from a random cell, adding cells that touch exactly one floor cell."""
        target = self._pick_size(spec, rng, 4)   # a branch needs at least 4 tiles
        if target is None:
            return None
        grid = self._empty_grid(spec)
        grid[rng.randrange(spec.rows)][rng.randrange(spec.columns)] = True
        count = 1
        has_branch = False

        while count < target:
            options = self._growth_cells(grid, spec)
            if len(options) == 0:
                return None
            if count >= 3 and not has_branch:
                branching = []
                for option in options:
                    if self._count_floor_neighbors(grid, spec, option[2], option[3]) >= 2:
                        branching.append(option)
                if len(branching) > 0:
                    options = branching
            r, c, parent_r, parent_c = rng.choice(options)
            grid[r][c] = True
            count = count + 1
            if self._count_floor_neighbors(grid, spec, parent_r, parent_c) >= 3:
                has_branch = True
        return grid

        #GENERAL
    def _touching_cells(self, grid, spec):
        """Wall cells that touch at least one floor cell."""
        result = []
        for r in range(spec.rows):
            for c in range(spec.columns):
                if grid[r][c]:
                    continue
                if self._count_floor_neighbors(grid, spec, r, c) >= 1:
                    result.append((r, c))
        return result

    def _make_general(self, spec, rng):
        """A connected floor of random shape; loops are allowed."""
        target = self._pick_size(spec, rng, 1)
        if target is None:
            return None
        grid = self._empty_grid(spec)
        grid[rng.randrange(spec.rows)][rng.randrange(spec.columns)] = True
        count = 1

        while count < target:
            options = self._touching_cells(grid, spec)
            if len(options) == 0:
                return None
            r, c = rng.choice(options)
            grid[r][c] = True
            count = count + 1
        return grid
