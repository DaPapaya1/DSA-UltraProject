"""TODO: build a canonical level using the injected terrain generator."""
from src.api import LevelDefinition, LevelSpecification, TerrainGeneratorContract
import random

class LevelGenerator:
    """Use the supplied TerrainGeneratorContract; do not instantiate a replacement."""

    def __init__(self, terrain_generator: TerrainGeneratorContract) -> None:
        self.__terrain_generator = terrain_generator
        #raise NotImplementedError("TODO LevelGenerator: retain injected generator and implement generate_level")

    def generate_level(self, specification: LevelSpecification, seed: int) -> LevelDefinition:
        # Preserve specification identities and seed; choose valid opposite endpoints.
        terrain = self.__terrain_generator.generate_terrain(specification.terrain_spec, seed)
        #print(f"Generated terrain: {terrain}")
        print(terrain.terrain_rows)
        #raise NotImplementedError("TODO LevelGenerator.generate_level")
''' 
    def _route_distances(self, terrain_rows):
        """Return a dict of {Position: distance_from_start} for all reachable positions."""
        raise NotImplementedError("TODO LevelGenerator._route_distances")
'''
