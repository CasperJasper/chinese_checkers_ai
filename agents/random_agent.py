from random import Random

class RandomAgent:
    def __init__(self, seed=None):
        self.rng = Random(seed)
    def choose_move(self, legal_moves):
        if not legal_moves:
            return None

        return self.rng.choice(legal_moves)