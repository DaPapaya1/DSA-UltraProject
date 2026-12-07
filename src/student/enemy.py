"""TODO: implement initial enemy data; introductory gameplay has no enemies."""
from src.api import EnemyDefinition, Position


class Enemy:
    """Expose read-only identity, position, and nonnegative encounter penalty."""

    def __init__(self, enemy_id: str, position: Position, encounter_penalty: int) -> None:

        if isinstance(encounter_penalty, bool) or not isinstance(encounter_penalty, int):
            raise TypeError("ERROR: encounter_penalty must be an integer.")
        
        if encounter_penalty < 0:
            raise ValueError("ERROR: encounter_penalty must be greater or equal to zero(0).")

        if not isinstance(enemy_id, str):
            raise TypeError("ERROR: enemy_id must be a string.")

        if not enemy_id.strip():
            raise ValueError("ERROR: enemy_id is blank.")

        if not isinstance(position, Position):
            raise TypeError("ERROR: invalid position.")

        definition = EnemyDefinition(enemy_id, position, encounter_penalty)

        self.__enemy_id = definition.enemy_id
        self.__position = definition.position
        self.__encounter_penalty = definition.encounter_penalty

    @property
    def enemy_id(self) -> str:
        return self.__enemy_id

    @property
    def position(self) -> Position:
        return self.__position

    @property
    def encounter_penalty(self) -> int:
        return self.__encounter_penalty
