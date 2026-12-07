"""TODO: select one public action from each immutable world observation."""
from src.api import WorldAction, WorldSnapshot

"""
Idea: a breadth-first search (a QUEUE) explores every situation the explorer
can reach, one turn at a time. Each situation remembers its PARENT, so the
route can be rebuilt by walking back along the links.

Done so far : moves, collect, engage, best-score route, exit (no patrols).
Not done yet: moving patrols, WAIT, deadlines, a smarter fallback.
"""
from collections import deque

from src.api import WorldAction, WorldActionType, WorldSnapshot

# (action, row change, column change)
MOVES = [
    (WorldActionType.MOVE_NORTH, -1, 0),
    (WorldActionType.MOVE_SOUTH, 1, 0),
    (WorldActionType.MOVE_WEST, 0, -1),
    (WorldActionType.MOVE_EAST, 0, 1),
]


class SearchNode:
    """One situation in the search, linked to the situation before it."""

    def __init__(self, row, column, collected, defeated, turn, parent, action):
        self.row = row
        self.column = column
        self.collected = collected   # list of True/False, one per artifact
        self.defeated = defeated     # list of True/False, one per enemy
        self.turn = turn
        self.parent = parent         # the node we came from (None at the start)
        self.action = action         # the action that led here


class AgentController:
    """A new controller is constructed for each run; arrival still needs EXIT."""

    def __init__(self) -> None:
        self._plan = []   # list of (row, column, turn, action)

    def choose_action(self, state: WorldSnapshot, agent_id: str) -> WorldAction:
        here = (state.agent_position.row, state.agent_position.column, state.turn)
        # If the plan does not match where we really are, make a new one.
        if len(self._plan) == 0 or self._plan[0][:3] != here:
            self._plan = self._make_plan(state)
        if len(self._plan) > 0:
            return self._plan.pop(0)[3]
        return WorldAction(WorldActionType.EXIT)   # TODO: better fallback

    def _make_plan(self, state):
        level = state.level
        self._rows = level.terrain.terrain_rows
        self._goal = (level.exit.row, level.exit.column)
        self._state = state

        # Artifacts and enemies as parallel lists (index i matches).
        self._artifacts = list(level.artifacts)
        self._enemies = list(level.enemies)
        collected = []
        for artifact in self._artifacts:
            collected.append(artifact.artifact_id in state.collected_artifact_ids)
        defeated = []
        for enemy in self._enemies:
            defeated.append(enemy.enemy_id in state.defeated_enemy_ids)

        start = SearchNode(state.agent_position.row, state.agent_position.column,
                           collected, defeated, state.turn, None, None)
        queue = deque([start])
        seen = set()
        seen.add(self._key(start))
        best_node = None
        best_result = None   # (score, -cost): bigger is better

        while len(queue) > 0:
            node = queue.popleft()
            if (node.row, node.column) == self._goal and node.turn < state.max_turns:
                result = self._score(node)
                if best_result is None or result > best_result:
                    best_result = result
                    best_node = node
            if node.turn + 1 >= state.max_turns:
                continue
            for child in self._children(node):
                key = self._key(child)
                if key not in seen:
                    seen.add(key)
                    queue.append(child)

        if best_node is None:
            return []
        return self._rebuild_plan(best_node)

    def _key(self, node):
        """Same value for two nodes in the same situation."""
        return (node.row, node.column, tuple(node.collected), tuple(node.defeated))

    def _score(self, node):
        """(score, -cost) if we exit from this node (EXIT uses one more turn)."""
        state = self._state
        penalties = 0
        for i in range(len(node.defeated)):
            if node.defeated[i]:
                penalties = penalties + self._enemies[i].encounter_penalty
        value = 0
        for i in range(len(node.collected)):
            if node.collected[i]:
                value = value + self._artifacts[i].value
        cost = node.turn + 1 + penalties
        excess = max(0, cost - state.baseline_cost)
        if excess >= state.zero_score_excess:
            return (0, -cost)
        return (max(0, state.base_points + value - state.deduction_rate * excess), -cost)

    def _children(self, node):
        """Every situation reachable with one legal action."""
        children = []
        turn = node.turn + 1
        for action_type, dr, dc in MOVES:
            r = node.row + dr
            c = node.column + dc
            if r < 0 or r >= len(self._rows) or c < 0 or c >= len(self._rows[0]):
                continue
            if self._rows[r][c] != ".":
                continue
            blocked = False
            for i in range(len(self._enemies)):
                pos = self._enemies[i].position
                if not node.defeated[i] and (pos.row, pos.column) == (r, c):
                    blocked = True
            if not blocked:
                children.append(SearchNode(r, c, node.collected, node.defeated,
                                           turn, node, WorldAction(action_type)))

        for i in range(len(self._artifacts)):   # collect on our tile
            pos = self._artifacts[i].position
            if not node.collected[i] and (pos.row, pos.column) == (node.row, node.column):
                new_collected = list(node.collected)
                new_collected[i] = True
                action = WorldAction(WorldActionType.COLLECT, target_id=self._artifacts[i].artifact_id)
                children.append(SearchNode(node.row, node.column, new_collected,
                                           node.defeated, turn, node, action))

        for i in range(len(self._enemies)):     # engage a neighbor
            pos = self._enemies[i].position
            distance = abs(pos.row - node.row) + abs(pos.column - node.column)
            if not node.defeated[i] and distance == 1:
                new_defeated = list(node.defeated)
                new_defeated[i] = True
                action = WorldAction(WorldActionType.ENGAGE, target_id=self._enemies[i].enemy_id)
                children.append(SearchNode(node.row, node.column, node.collected,
                                           new_defeated, turn, node, action))
        return children

    def _rebuild_plan(self, last_node):
        """Walk back along the parent links; a stack reverses the order."""
        stack = []
        node = last_node
        while node.parent is not None:
            stack.append((node.parent.row, node.parent.column, node.parent.turn, node.action))
            node = node.parent
        plan = []
        while len(stack) > 0:
            plan.append(stack.pop())
        plan.append((last_node.row, last_node.column, last_node.turn, WorldAction(WorldActionType.EXIT)))
        return plan