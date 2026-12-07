"""TODO: implement your character's immutable, canonical public identity."""
from src.api import CharacterDefinition


class Character:
    """Character(agent_id); expose a read-only str agent_id property."""

    def __init__(self, agent_id: str) -> None:
        # Validate using public canonical values and retain your own state.
        if not isinstance(agent_id,str):
            raise TypeError("ERROR: agent_id should be a string.")
        if not agent_id.strip():
            raise ValueError("ERROR: agent_id must not be empty.")
        
        definition = CharacterDefinition(agent_id)

        self._agent_id = definition.agent_id

    @property
    def agent_id(self) -> str:
        return self._agent_id
