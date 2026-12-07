"""
Done: straight, bent (L-shape only).  Not done: general, branching tree.
"""
import random

from src.api import GenerationFailure, Terrain, TerrainGenerationSpec, TerrainTopology

# Up, down, left, right.
DIRECTIONS = [(-1, 0), (1, 0), (0, -1), (0, 1)]


class TerrainGenerator:
    """Creates terrain for some of the topologies."""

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
            grid = None   #TODO: branching tree
        else:
            pass
            #grid = self._make_general(spec, rng)

        if grid is None:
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
        """An L-shaped path: along the top row, then down one column."""

        # ....
        # ###.
        # ....
        # .###
        # ....
        """
        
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
        return None #adjust here to handle the case where it can handle different bent shapes.

