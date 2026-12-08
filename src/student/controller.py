"""Select one public action from each immutable world observation.

Idea: a breadth-first search (a QUEUE) explores every situation the explorer
can reach, one turn at a time. Each situation remembers its PARENT, so the
route can be rebuilt by walking back along the links.

Done: moves, collect, engage, WAIT, best-score route, exit,
      visible patrols (repeating schedule, phase), deadline.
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
        if WorldActionType.WAIT in state.allowed_actions:
            return WorldAction.wait()          # no safe plan found: do nothing
        return WorldAction(WorldActionType.EXIT)

    def _make_plan(self, state):
        level = state.level
        self._rows = level.terrain.terrain_rows
        self._goal = (level.exit.row, level.exit.column)
        self._state = state
        self._can_wait = WorldActionType.WAIT in state.allowed_actions

        # The last turn on which an accepted action may happen.
        self._limit = state.max_turns
        if state.deadline_turn is not None:
            self._limit = min(self._limit, state.deadline_turn)

        # Patrols move on a schedule and cannot be engaged, so they are NOT static enemies.
        self._patrols = list(level.patrols)
        patrol_ids = []
        for patrol in self._patrols:
            patrol_ids.append(patrol.enemy_id)
        self._base_turn = state.turn
        self._phase0 = []        # each patrol's phase right now
        for patrol in self._patrols:
            phase = (patrol.initial_phase + state.turn) % len(patrol.positions)
            for observation in state.enemy_observations:
                if observation.enemy_id == patrol.enemy_id and observation.phase is not None:
                    phase = observation.phase
            self._phase0.append(phase)
        self._cells_at = {}      # turn -> set of cells occupied by patrols

        # Artifacts and static enemies as parallel lists (index i matches).
        self._artifacts = list(level.artifacts)
        self._enemies = []
        for enemy in level.enemies:
            if enemy.enemy_id not in patrol_ids:
                self._enemies.append(enemy)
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
            # EXIT is one more accepted action, so it must still fit before the limit.
            if (node.row, node.column) == self._goal and node.turn < self._limit:
                result = self._score(node)
                if best_result is None or result > best_result:
                    best_result = result
                    best_node = node
            if node.turn + 1 >= self._limit:
                continue
            for child in self._children(node):
                key = self._key(child)
                if key not in seen:
                    seen.add(key)
                    queue.append(child)

        if best_node is None:
            return []
        return self._rebuild_plan(best_node)

    def _patrol_cells(self, turn):
        """Cells occupied by patrols after `turn` accepted actions in total."""
        if turn not in self._cells_at:
            cells = set()
            for i in range(len(self._patrols)):
                positions = self._patrols[i].positions
                phase = (self._phase0[i] + turn - self._base_turn) % len(positions)
                cells.add((positions[phase].row, positions[phase].column))
            self._cells_at[turn] = cells
        return self._cells_at[turn]

    def _key(self, node):
        """Same value for two nodes in the same situation."""
        key = (node.row, node.column, tuple(node.collected), tuple(node.defeated))
        if len(self._patrols) > 0:
            key = key + (node.turn,)    # with patrols, WHEN you are somewhere matters
        return key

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
        """Every situation reachable with one legal, safe action."""
        children = []
        turn = node.turn + 1
        now = self._patrol_cells(node.turn)     # occupied when the action starts
        after = self._patrol_cells(turn)        # occupied once the action is done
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
            if blocked:
                continue
            if (r, c) in now:       # a patrol is there when the move starts: rejected
                continue
            if (r, c) in after:     # a patrol moves onto us right after: run ends
                continue
            children.append(SearchNode(r, c, node.collected, node.defeated,
                                       turn, node, WorldAction(action_type)))

        # Actions that keep the explorer on the same tile are only safe
        # if no patrol arrives on this tile after the action.
        if (node.row, node.column) not in after:
            if self._can_wait:
                children.append(SearchNode(node.row, node.column, node.collected,
                                           node.defeated, turn, node, WorldAction.wait()))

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
