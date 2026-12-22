
Coord = tuple[int, int]

def hex_distance(start: Coord, end: Coord) -> int:
    dq = end[0] -start[0]
    dr = end[1] - start[1]
    return max(abs(dq), abs(dr), abs(dq+dr))

def goal_distances(
        marbles: list[Coord], goal:set[Coord]
) -> list[int]:
    # Return each marbles' distance to its nearest goal cell
    return [
        min(hex_distance(marble, cell) for cell in goal)
        for marble in marbles
    ]

def distance_score(distances: list[int]) -> float:
    # Score one side. The higher, the better.
    return -sum(distances)

def positional_score(
        distances: list[int], *, straggler_weight: float = 0.25
) -> float:
    # Score one side, with extra weight on the farthest marble.
    farthest = max(distances, default=0)
    return distance_score(distances) - straggler_weight *farthest**2


