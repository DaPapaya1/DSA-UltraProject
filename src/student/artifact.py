"""TODO: implement initial artifact data; introductory gameplay has no artifacts."""
from src.api import ArtifactDefinition, Position


class Artifact:
    """Expose read-only canonical identity, position, and nonnegative value."""

    def __init__(self, artifact_id: str, position: Position, value: int) -> None:
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError("ERROR: value must be an integer.")
        if value < 0:
            raise ValueError("ERROR: value must be greater or equal to zero(0).")

        if not isinstance(artifact_id, str):
            raise TypeError("ERROR: artifact_id must be a string.") 

        if not artifact_id.strip():
            raise ValueError("ERROR: artifact_id is blank.")

        if not isinstance(position, Position):
            raise TypeError("ERROR: invalid position.")

        definition = ArtifactDefinition(artifact_id, position, value)

        self.__artifact_id = definition.artifact_id
        self.__position = definition.position
        self.__value = definition.value

    @property
    def artifact_id(self) -> str:
        return self.__artifact_id

    @property
    def position(self) -> Position:
        return self.__position

    @property
    def value(self) -> int:
        return self.__value

