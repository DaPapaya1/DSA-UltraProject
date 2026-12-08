"""LevelGenerator: builds a level on top of the injected terrain generator.
TODO:
Done: terrain request with retries, start/exit choice, artifacts, enemies.
The terrain itself always comes from the terrain generator we are given.
"""
import random
from collections import deque

from src.api import (
    GenerationFailure, LevelDefinition, LevelSpecification, Position,
    TerrainGeneratorContract, TerrainTopology,
    to_artifact_definition, to_character_definition, to_enemy_definition,
)
from src.student.artifact import Artifact
from src.student.character import Character
from src.student.enemy import Enemy

# Up, down, left, right.
DIRECTIONS = [(-1, 0), (1, 0), (0, -1), (0, 1)]


class LevelGenerator:
    """Use the supplied TerrainGeneratorContract; do not instantiate a replacement."""

    def __init__(self, terrain_generator: TerrainGeneratorContract) -> None:
        self.__terrain_generator = terrain_generator

    def generate_level(self, specification: LevelSpecification, seed: int) -> LevelDefinition:
        spec = specification
        # Each attempt asks for a terrain with the next seed (seed, seed+1, ...).
        for attempt in range(spec.max_attempts):
            try:
                terrain = self.__terrain_generator.generate_terrain(spec.terrain_spec, seed + attempt)
            except GenerationFailure:
                continue
            rng = random.Random(seed + attempt)
            level = self._build_level(spec, seed, terrain, rng)
            if level is not None:
                return level
        raise GenerationFailure("LevelGenerator", "no valid level found within the attempt limit")

    # ------------------------------------------------------------ map helpers
    def _floor_neighbors(self, rows, r, c):
        """Floor tiles next to (r, c), in a fixed order."""
        result = []
        for dr, dc in DIRECTIONS:
            nr = r + dr
            nc = c + dc
            if 0 <= nr < len(rows) and 0 <= nc < len(rows[0]) and rows[nr][nc] == ".":
                result.append((nr, nc))
        return result

    def _floor_tiles(self, rows):
        tiles = []
        for r in range(len(rows)):
            for c in range(len(rows[0])):
                if rows[r][c] == ".":
                    tiles.append((r, c))
        return tiles

    def _route_distances(self, rows, start, blocked_a=None, blocked_b=None):
        """Breadth-first search. Returns a dict {(row, column): steps from start}.

        Tiles that cannot be reached are simply not in the dict. If blocked_a
        and blocked_b are given, the connection between those two neighboring
        tiles is treated as removed.
        """
        distances = {start: 0}
        queue = deque()
        queue.append(start)
        while len(queue) > 0:
            current = queue.popleft()
            for neighbor in self._floor_neighbors(rows, current[0], current[1]):
                if (current == blocked_a and neighbor == blocked_b) or \
                   (current == blocked_b and neighbor == blocked_a):
                    continue
                if neighbor not in distances:
                    distances[neighbor] = distances[current] + 1
                    queue.append(neighbor)
        return distances

    def _shortest_path(self, rows, start, goal):
        """List of tiles from start to goal (BFS, remembering where we came from)."""
        came_from = {start: None}
        queue = deque()
        queue.append(start)
        while len(queue) > 0:
            current = queue.popleft()
            if current == goal:
                break
            for neighbor in self._floor_neighbors(rows, current[0], current[1]):
                if neighbor not in came_from:
                    came_from[neighbor] = current
                    queue.append(neighbor)
        path = []
        tile = goal
        while tile is not None:
            path.append(tile)
            tile = came_from[tile]
        path.reverse()
        return path

    def _has_alternate_path(self, rows, start, goal):
        """True if there are two different routes from start to goal.

        Take one shortest path and remove each of its connections in turn.
        If the goal can still be reached after removing one, a second route exists.
        """
        path = self._shortest_path(rows, start, goal)
        for i in range(len(path) - 1):
            distances = self._route_distances(rows, start, path[i], path[i + 1])
            if goal in distances:
                return True
        return False

    # ----------------------------------------------------------- level building
    def _build_level(self, spec, seed, terrain, rng):
        rows = terrain.terrain_rows
        tiles = self._floor_tiles(rows)
        if len(tiles) < 2:
            return None

        # Count branch tiles (3+ neighbors) and dead ends (1 neighbor).
        branches = 0
        dead_ends = 0
        leaves = []
        for tile in tiles:
            count = len(self._floor_neighbors(rows, tile[0], tile[1]))
            if count >= 3:
                branches = branches + 1
            if count == 1:
                dead_ends = dead_ends + 1
                leaves.append(tile)
        if branches < spec.min_branch_tiles or dead_ends > spec.max_dead_end_tiles:
            return None

        # Paths and trees must start and end on a leaf (a dead-end tile).
        if spec.terrain_spec.topology == TerrainTopology.GENERAL:
            candidates = tiles
        else:
            candidates = leaves

        # Collect every allowed (start, exit) pair. The first number is the
        # negative distance, so sorting puts the longest routes first.
        pairs = []
        for start in candidates:
            distances = self._route_distances(rows, start)
            for goal in candidates:
                if goal == start or goal not in distances:
                    continue
                d = distances[goal]
                if spec.min_route_moves <= d <= spec.max_route_moves:
                    pairs.append([-d, 0, start, goal])
        if len(pairs) == 0:
            return None
        # Shuffle first (seeded), then sort, so equally long routes vary by seed.
        rng.shuffle(pairs)
        for i in range(len(pairs)):
            pairs[i][1] = i
        pairs.sort()

        start = None
        goal = None
        for pair in pairs:
            if spec.require_alternate_path and not self._has_alternate_path(rows, pair[2], pair[3]):
                continue
            start = pair[2]
            goal = pair[3]
            break
        if start is None:
            return None

        return self._place_entities(spec, seed, terrain, rng, tiles, start, goal)

    def _place_entities(self, spec, seed, terrain, rng, tiles, start, goal):
        # Tiles where artifacts may go, and tiles where enemies may go.
        artifact_tiles = []
        enemy_tiles = []
        for tile in tiles:
            on_endpoint = (tile == start or tile == goal)
            if on_endpoint and not spec.allow_entities_on_endpoints:
                continue
            artifact_tiles.append(tile)
            if tile != start:          # an enemy may never start on the start tile
                enemy_tiles.append(tile)

        if spec.enemy_count > 0 and len(enemy_tiles) == 0:
            return None
        if spec.artifact_count > 0 and len(artifact_tiles) == 0:
            return None

        enemy_spots = self._pick_spots(rng, enemy_tiles, spec.enemy_count, spec.allow_entity_overlap)
        if enemy_spots is None:
            return None
        if not spec.allow_entity_overlap:
            # Artifacts must not share a tile with an enemy.
            free_tiles = []
            for tile in artifact_tiles:
                if tile not in enemy_spots:
                    free_tiles.append(tile)
            artifact_tiles = free_tiles
        artifact_spots = self._pick_spots(rng, artifact_tiles, spec.artifact_count, spec.allow_entity_overlap)
        if artifact_spots is None:
            return None

        artifacts = []
        for i in range(len(artifact_spots)):
            value = rng.randint(spec.artifact_value_min, spec.artifact_value_max)
            position = Position(artifact_spots[i][0], artifact_spots[i][1])
            artifacts.append(to_artifact_definition(Artifact("artifact-" + str(i), position, value)))

        enemies = []
        for i in range(len(enemy_spots)):
            penalty = rng.randint(spec.enemy_penalty_min, spec.enemy_penalty_max)
            position = Position(enemy_spots[i][0], enemy_spots[i][1])
            enemies.append(to_enemy_definition(Enemy("enemy-" + str(i), position, penalty)))

        return LevelDefinition(
            level_id=spec.level_id,
            profile_id=spec.profile_id,
            seed=seed,
            terrain=terrain,
            start=Position(start[0], start[1]),
            exit=Position(goal[0], goal[1]),
            character=to_character_definition(Character(spec.agent_id)),
            artifacts=tuple(artifacts),
            enemies=tuple(enemies),
        )

    def _pick_spots(self, rng, tiles, count, allow_repeat):
        """Choose `count` tiles. Returns None if there are not enough tiles."""
        spots = []
        if count == 0:
            return spots
        if allow_repeat:
            for i in range(count):
                spots.append(tiles[rng.randrange(len(tiles))])
            return spots
        if count > len(tiles):
            return None
        return rng.sample(tiles, count)
